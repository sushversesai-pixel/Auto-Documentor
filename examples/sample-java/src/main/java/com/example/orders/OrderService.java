package com.example.orders;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/**
 * Stores and queries customer orders in memory.
 */
public class OrderService extends BaseService<Order> {
    private final List<Order> orders = new ArrayList<>();

    /**
     * Add an order to the service.
     * @param order order to add
     */
    public void addOrder(Order order) {
        orders.add(order);
        count = orders.size();
    }

    /**
     * Find an order by its identifier.
     * @param id order identifier
     * @return the matching order when present
     */
    public Optional<Order> findOrder(String id) {
        return orders.stream().filter(o -> o.getId().equals(id)).findFirst();
    }

    public double totalRevenue() {
        return orders.stream().mapToDouble(Order::getTotal).sum();
    }

    private void clear() {
        orders.clear();
    }
}
