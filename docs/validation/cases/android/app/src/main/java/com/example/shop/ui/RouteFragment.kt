package com.example.shop.ui

import com.example.shop.App

class RouteFragment {
    fun onDongle(id: String) {
        App.db.cacheToken(id)
    }
}
