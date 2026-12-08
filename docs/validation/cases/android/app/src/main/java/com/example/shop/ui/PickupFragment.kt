package com.example.shop.ui

import com.example.shop.App

class PickupFragment {
    fun onDevice(id: String) {
        App.db.cacheToken(id)
    }
}
