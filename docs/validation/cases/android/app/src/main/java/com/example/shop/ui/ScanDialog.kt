package com.example.shop.ui

import com.example.shop.App

class ScanDialog {
    fun onScan(code: String) {
        App.db.insertScan(code)
    }
}
