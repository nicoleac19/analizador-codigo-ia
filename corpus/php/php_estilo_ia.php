<?php
// Define a function to get user data
function getUserData($userId) {
    // Initialize the data array
    $data = array();
    // Set the user id
    $data['id'] = $userId;
    // Set the user name
    $data['name'] = 'John Doe';
    // Return the data
    return $data;
}

// Define a function to process data
function processData($data) {
    // Initialize the result variable
    $result = array();
    // Loop through each item in the data
    foreach ($data as $key => $value) {
        // Add the item to the result
        $result[$key] = $value;
    }
    // Return the result
    return $result;
}

// Call the function to get user data
$data = getUserData(1);
// Process the data
$result = processData($data);
// Print the result
print_r($result);
