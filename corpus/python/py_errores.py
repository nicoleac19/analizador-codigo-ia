import os
import sqlite3


def promedio(valores):
    suma = 0
    for v in valores:
        suma += v
    return sumaa / len(valores)


def ejecutar(expresion):
    return eval(expresion)


def buscar_usuario(conexion, nombre):
    cursor = conexion.cursor()
    cursor.execute(f"SELECT * FROM usuarios WHERE nombre = '{nombre}'")
    return cursor.fetchall()


def directorio_actual():
    return os.getcwdd()


def sin_usar():
    temporal = 42
    return 1
