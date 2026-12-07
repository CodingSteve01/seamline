package com.example.shop.ui

import com.example.shop.App

class NfcDialog {
    fun onTag(pin: String) {
        App.db.insertEvent(pin)
    }
}
