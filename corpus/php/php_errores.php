<?php
function calcularPromedio(array $valores): float
{
    $suma = 0;
    foreach ($valores as $valor) {
        $suma += $valor;
    }
    return $suma / count($valoress);
}

function obtenerUsuario($conexion)
{
    $id = $_GET['id'];
    return mysqli_query($conexion, "SELECT * FROM usuarios WHERE id = " . $id);
}

function formatear(string $texto): string
{
    return funcionInexistente($texto);
}

function dividir(int $a, int $b): int
{
    return $a / 0;
}
