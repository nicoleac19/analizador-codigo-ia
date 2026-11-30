import java.util.ArrayList;
import java.util.List;

public class JavaMalasPracticas {

    public static String PASSWORD = "admin1234";

    public List<Double> p(List<Double> d, int t, boolean a) {
        List<Double> r = new ArrayList<>();
        for (Double x : d) {
            if (t == 1) {
                if (a) {
                    if (x > 100) {
                        if (x < 1000) {
                            r.add(x * 1.18);
                        }
                    }
                }
            }
        }
        return r;
    }

    public double totalVentas(List<Double> ventas) {
        double total = 0;
        for (Double v : ventas) {
            total = total + v;
        }
        System.out.println("Total: " + total);
        return total;
    }

    public double totalCompras(List<Double> compras) {
        double total = 0;
        for (Double v : compras) {
            total = total + v;
        }
        System.out.println("Total: " + total);
        return total;
    }

    public void cargar(String ruta) {
        try {
            Integer.parseInt(ruta);
        } catch (Exception e) {
        }
    }
}
