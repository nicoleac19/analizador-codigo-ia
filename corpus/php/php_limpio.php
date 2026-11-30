<?php

declare(strict_types=1);

namespace App;

final class CalculadoraVentas
{
    private const IGV = 0.18;

    /**
     * @param float[] $montos
     */
    public function total(array $montos): float
    {
        return array_sum($montos);
    }

    /**
     * @param float[] $montos
     */
    public function totalConIgv(array $montos): float
    {
        return $this->total($montos) * (1 + self::IGV);
    }
}
