import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

/**
 * Gestiona el inventario de productos de una tienda.
 */
public class JavaInventario {

    private final Map<String, Integer> stock = new HashMap<>();

    /**
     * Agrega unidades de un producto al inventario.
     *
     * @param sku      identificador del producto
     * @param cantidad unidades a agregar (debe ser positiva)
     */
    public void agregar(String sku, int cantidad) {
        if (cantidad <= 0) {
            throw new IllegalArgumentException("La cantidad debe ser positiva");
        }
        stock.merge(sku, cantidad, Integer::sum);
    }

    /**
     * Retira unidades de un producto.
     *
     * @param sku      identificador del producto
     * @param cantidad unidades a retirar
     * @return true si había stock suficiente
     */
    public boolean retirar(String sku, int cantidad) {
        int actual = stock.getOrDefault(sku, 0);
        if (cantidad <= 0 || actual < cantidad) {
            return false;
        }
        stock.put(sku, actual - cantidad);
        return true;
    }

    /**
     * Consulta el stock de un producto.
     *
     * @param sku identificador del producto
     * @return unidades disponibles, si el producto existe
     */
    public Optional<Integer> consultar(String sku) {
        return Optional.ofNullable(stock.get(sku));
    }
}
