from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_mysqldb import MySQL
import MySQLdb.cursors
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
from decimal import Decimal
import hashlib

app = Flask(__name__)

app.config['MYSQL_HOST'] = "localhost"
app.config['MYSQL_USER'] = "root"
app.config['MYSQL_PASSWORD'] = "Kesadilla94"
app.config['MYSQL_DB'] = "payment_system"
app.secret_key = 'mysecretkey'

mysql = MySQL(app)

def validar_pago(tarjeta_id, cvv_input, monto):
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM Tarjeta WHERE tarjeta_id = %s", (tarjeta_id,))
    tarjeta = cursor.fetchone()
    cursor.close()
    
    if not tarjeta:
        return False, "Tarjeta no encontrada"
    
    if not tarjeta['verificada']:
        return False, "Tarjeta no verificada"
    
    if tarjeta['fecha_expiracion'] < date.today():
        return False, "Tarjeta expirada"
    
    cvv_hash = hashlib.sha256(cvv_input.encode()).hexdigest()
    if cvv_hash != tarjeta['cvv_hash']:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "UPDATE Tarjeta SET intentos_fallidos = intentos_fallidos + 1 WHERE tarjeta_id = %s",
            (tarjeta_id,)
        )
        mysql.connection.commit()
        cursor.close()
        return False, "CVV incorrecto"
    
    if tarjeta['intentos_fallidos'] >= 3:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "UPDATE Tarjeta SET estatus = 'bloqueada' WHERE tarjeta_id = %s",
            (tarjeta_id,)
        )
        mysql.connection.commit()
        cursor.close()
        return False, "Tarjeta bloqueada por intentos excedidos"
    
    if tarjeta['saldo'] < Decimal(monto):
        return False, "Fondos insuficientes"
    
    if tarjeta['estatus'] == 'bloqueada':
        return False, "Tarjeta bloqueada"
    
    if Decimal(monto) < Decimal('0.01'):
        return False, "Monto inválido"
    
    if Decimal(monto) > Decimal('50000.00'):
        return False, "Monto excede límite máximo (50,000)"
    
    return True, "Pago autorizado"

@app.route('/')
def index():
    if 'usuario_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM Usuario WHERE email = %s", (email,))
        usuario = cursor.fetchone()
        cursor.close()
        
        if usuario and check_password_hash(usuario['password_hash'], password):
            session['usuario_id'] = usuario['rfc']
            session['nombre'] = usuario['nombre_completo']
            flash('Inicio de sesión exitoso', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Email o contraseña incorrectos', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        rfc = request.form['rfc']
        email = request.form['email']
        password = request.form['password']
        nombre = request.form['nombre']
        
        cursor = mysql.connection.cursor()
        
        try:
            password_hash = generate_password_hash(password)
            cursor.execute(
                "INSERT INTO Usuario (rfc, email, password_hash, nombre_completo) VALUES (%s, %s, %s, %s)",
                (rfc, email, password_hash, nombre)
            )
            mysql.connection.commit()
            cursor.close()
            flash('Registro exitoso. Por favor inicia sesión', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            cursor.close()
            flash('El RFC o email ya está registrado', 'error')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Sesión cerrada', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute(
        "SELECT * FROM Tarjeta WHERE usuario_id = %s ORDER BY tarjeta_id DESC",
        (session['usuario_id'],)
    )
    tarjetas = cursor.fetchall()
    cursor.close()
    
    saldo_total = sum(t['saldo'] for t in tarjetas)
    
    return render_template('dashboard.html', tarjetas=tarjetas, saldo_total=saldo_total)

@app.route('/add_card', methods=['GET', 'POST'])
def add_card():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        alias = request.form['alias']
        numero = request.form['numero']
        cvv = request.form['cvv']
        mes_exp = request.form['mes_exp']
        anio_exp = request.form['anio_exp']
        
        if len(numero) != 16 or not numero.isdigit():
            flash('Número de tarjeta inválido (debe ser 16 dígitos)', 'error')
            return render_template('add_card.html')
        
        if len(cvv) != 3 or not cvv.isdigit():
            flash('CVV inválido (debe ser 3 dígitos)', 'error')
            return render_template('add_card.html')
        
        numero_oculto = f"**** **** **** {numero[-4:]}"
        
        fecha_exp = f"{anio_exp}-{mes_exp.zfill(2)}-01"
        
        dato_encriptado = hashlib.sha256(numero.encode()).hexdigest()
        cvv_hash = hashlib.sha256(cvv.encode()).hexdigest()
        
        cursor = mysql.connection.cursor()
        cursor.execute(
            """INSERT INTO Tarjeta 
            (usuario_id, alias_tarjeta, numero_oculto, dato_real_encriptado, 
            cvv_hash, fecha_expiracion, saldo, verificada) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (session['usuario_id'], alias, numero_oculto, dato_encriptado, 
             cvv_hash, fecha_exp, 10000.00, True)
        )
        mysql.connection.commit()
        cursor.close()
        
        flash('Tarjeta registrada exitosamente con saldo de $10,000', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('add_card.html')

@app.route('/make_payment', methods=['GET', 'POST'])
def make_payment():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute(
        "SELECT * FROM Tarjeta WHERE usuario_id = %s AND estatus = 'activa'",
        (session['usuario_id'],)
    )
    tarjetas = cursor.fetchall()
    
    if request.method == 'POST':
        tarjeta_id = request.form['tarjeta_id']
        monto = request.form['monto']
        cvv_input = request.form['cvv']
        
        autorizado, mensaje = validar_pago(tarjeta_id, cvv_input, monto)
        
        if autorizado:
            cursor.execute(
                "UPDATE Tarjeta SET saldo = saldo - %s, intentos_fallidos = 0 WHERE tarjeta_id = %s",
                (monto, tarjeta_id)
            )
            mysql.connection.commit()
            
            cursor.execute(
                """INSERT INTO Transaccion (tarjeta_id, monto, estado, detalle_resultado) 
                VALUES (%s, %s, %s, %s)""",
                (tarjeta_id, monto, 'autorizado', mensaje)
            )
            mysql.connection.commit()
            
            transaccion_id = cursor.lastrowid 
            
            flash(f'Pago de ${monto} realizado exitosamente', 'success')
            return redirect(url_for('ticket', id_transaccion=transaccion_id))
        else:
            cursor.execute(
                """INSERT INTO Transaccion (tarjeta_id, monto, estado, detalle_resultado) 
                VALUES (%s, %s, %s, %s)""",
                (tarjeta_id, monto, 'rechazado', mensaje)
            )
            mysql.connection.commit()
            
            flash(f'Pago rechazado: {mensaje}', 'error')
        
        cursor.close()
        return redirect(url_for('transaction_history'))
    
    cursor.close()
    return render_template('make_payment.html', tarjetas=tarjetas)

@app.route('/transaction_history')
def transaction_history():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute(
        """SELECT t.*, tar.alias_tarjeta, tar.numero_oculto 
        FROM Transaccion t
        JOIN Tarjeta tar ON t.tarjeta_id = tar.tarjeta_id
        WHERE tar.usuario_id = %s
        ORDER BY t.fecha DESC
        LIMIT 20""",
        (session['usuario_id'],)
    )
    transacciones = cursor.fetchall()
    cursor.close()
    
    return render_template('transaction_history.html', transacciones=transacciones)

@app.route('/ticket/<int:id_transaccion>')
def ticket(id_transaccion):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    cursor.execute(
        """SELECT t.*, tar.alias_tarjeta, tar.numero_oculto, tar.usuario_id
        FROM Transaccion t
        JOIN Tarjeta tar ON t.tarjeta_id = tar.tarjeta_id
        WHERE t.transaccion_id = %s AND tar.usuario_id = %s""",
        (id_transaccion, session['usuario_id'])
    )
    transaccion = cursor.fetchone()
    cursor.close()
    
    if not transaccion:
        flash('Ticket no encontrado o acceso no autorizado', 'error')
        return redirect(url_for('transaction_history'))
    
    return render_template('ticket.html', transaccion=transaccion)

if __name__ == '__main__':
    app.run(debug=True)