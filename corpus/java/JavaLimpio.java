package pe.edu.uni.ventas;

import java.util.List;

/** Calcula totales de ventas. */
public final class JavaLimpio {

    private static final double IGV = 0.18;

    private JavaLimpio() {
    }

    /**
     * Suma los montos recibidos.
     *
     * @param montos lista de montos
     * @return suma de los montos
     */
    public static double total(final List<Double> montos) {
        double suma = 0;
        for (final double monto : montos) {
            suma += monto;
        }
        return suma;
    }

    /**
     * Calcula el total con IGV.
     *
     * @param montos lista de montos
     * @return total con IGV
     */
    public static double totalConIgv(final List<Double> montos) {
        return total(montos) * (1 + IGV);
    }
}
