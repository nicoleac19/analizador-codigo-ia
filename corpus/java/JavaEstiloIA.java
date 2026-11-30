import java.util.ArrayList;
import java.util.List;

// Main class for processing data
public class JavaEstiloIA {

    // Method to get data
    public static List<String> getData() {
        // Create a new list
        List<String> data = new ArrayList<>();
        // Add item 1
        data.add("item1");
        // Add item 2
        data.add("item2");
        // Return the data
        return data;
    }

    // Method to process data
    public static List<String> processData(List<String> data) {
        // Initialize the result list
        List<String> result = new ArrayList<>();
        // Loop through each item
        for (String item : data) {
            // Add item to result
            result.add(item);
        }
        // Return the result
        return result;
    }

    // Main method
    public static void main(String[] args) {
        // Get the data
        List<String> data = getData();
        // Process the data
        List<String> result = processData(data);
        // Print the result
        System.out.println(result);
    }
}
