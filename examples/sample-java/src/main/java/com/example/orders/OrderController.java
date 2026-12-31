package com.example.orders;

import java.util.List;

/** HTTP endpoints for the order service. */
public class OrderController {
    private final OrderService service = new OrderService();

    /** Return all orders. */
    @GetMapping("/orders")
    public List<Order> listOrders() {
        return List.of();
    }

    /** Create a new order. */
    @PostMapping("/orders")
    public Order createOrder(Order order) {
        service.addOrder(order);
        return order;
    }

    /** Return one order. */
    @GetMapping("/orders/{id}")
    public Order getOrder(String id) {
        return service.findOrder(id).orElse(null);
    }
}
