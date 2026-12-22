package com.smartirrigation.calculation;

public enum Priority {
    HIGH(3), MEDIUM(2), LOW(1);

    private final int rank;

    Priority(int rank) {
        this.rank = rank;
    }

    public int rank() {
        return rank;
    }
}
