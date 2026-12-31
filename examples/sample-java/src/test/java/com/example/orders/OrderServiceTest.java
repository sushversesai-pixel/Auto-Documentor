package com.example.orders;

/** Basic tests for the sample order service. */
public class OrderServiceTest {
    public void addsOrder() {
        OrderService service = new OrderService();
        service.addOrder(new Order("A1", 10.0));
        assertEquals(1, service.size());
    }
}
