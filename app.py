from flask import Flask, render_template, request, flash, redirect, url_for
from flask_mysqldb import MySQL
import MySQLdb.cursors
from datetime import date

app = Flask(__name__)

app.config['MYSQL_HOST'] = "localhost"
app.config['MYSQL_USER'] = "root"
app.config['MYSQL_PASSWORD'] = "Kesadilla94"
app.config['MYSQL_DB'] = "banco"
app.secret_key = 'mysecretkey'

mysql = MySQL(app)

@app.route('/')
def home():
    saludo = "Hola mundo"
    return render_template ('index.html', mensaje = saludo)

@app.route('/pago', methods = ['GET', 'POST'])
def pago():
    
    rfc_input = request.form.get('rfc_input', '').strip()
    nombre_input = request.form.get('nombre_input', '').strip()
    numero_input = request.form.get('numero_input', '').strip()
    fecha_input = request.form.get('fecha_input', '').strip()
    cvv_input = request.form.get('cvv_input', '').strip()
    monto_input = request.form.get('monto_input', '').strip()
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('select * from usuarios where rfc = %s', (rfc_input, )) 
    usuario = cursor.fetchone()
    cursor.close()
    
    try:
        if not usuario:
            flash('No existe el usuario')
            return redirect(url_for('home'))
            
        if usuario['rfc'] != rfc_input:
            flash('El RFC es incorrecto')
            return redirect(url_for('home'))
                
        if usuario['nombre'] != nombre_input:
            flash('Nombre incorrecto, pago no realizado')
            return redirect(url_for('home'))
        
        if usuario['tarjeta'] != numero_input:
            flash('Número de tarjeta incorrecto, pago no realizado')
            return redirect(url_for('home')) 
        
        if usuario['fecha_expiracion'] < date.today():
            flash('Fecha incorrecta o expirada, pago no realizado')
            return redirect(url_for('home'))
        
        if usuario['cvv'] != cvv_input:
            flash('Código de seguridad erróneo|')
            return redirect(url_for('home'))
            
        if usuario['fondos'] < float(monto_input):
            flash('Fondos insuficientes para procesar el pago')
            return redirect(url_for('home'))

        if usuario :
            flash ('Pago realizado con éxito')
            return redirect(url_for('home'))    
            
    except Exception:
        flash('Algo salió, por favor vuelvelo a intentar')
        return redirect(url_for('home'))
        
if __name__ == '__main__':
    app.run(debug=True)