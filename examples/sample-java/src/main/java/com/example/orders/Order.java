package com.example.orders;

/** A customer order with an identifier and total amount. */
public class Order {
    private final String id;
    private final double total;

    public Order(String id, double total) {
        this.id = id;
        this.total = total;
    }

    /** Return the order identifier. */
    public String getId() {
        return id;
    }

    public double getTotal() {
        return total;
    }
}
