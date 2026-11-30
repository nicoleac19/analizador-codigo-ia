<?php
$password = "root1234";

function f($a, $b)
{
    $x = array();
    foreach ($a as $i) {
        if ($i > 0) {
            if ($b == true) {
                if ($i % 2 == 0) {
                    if ($i < 100) {
                        $x[] = $i * 1.18;
                    }
                }
            }
        }
    }
    return $x;
}

function totalVentas($ventas)
{
    $t = 0;
    foreach ($ventas as $v) {
        $t = $t + $v['monto'];
    }
    echo "Total: " . $t;
    return $t;
}

function totalCompras($compras)
{
    $t = 0;
    foreach ($compras as $v) {
        $t = $t + $v['monto'];
    }
    echo "Total: " . $t;
    return $t;
}
