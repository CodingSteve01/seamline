package com.example.shop.ui

import com.example.shop.model.Order

class CheckoutFragment {
    fun confirm(order: Order) {
        order.save()
    }
}
