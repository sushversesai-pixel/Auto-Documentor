package com.example.orders;

/** Base class for services that keep an in-memory list of items. */
public abstract class BaseService<T> {
    protected int count = 0;

    /** Return the number of stored items. */
    public int size() {
        return count;
    }
}
