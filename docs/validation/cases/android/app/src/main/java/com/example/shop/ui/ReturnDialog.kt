package com.example.shop.ui

import com.example.shop.App

class ReturnDialog {
    fun submit(request: Any, isNew: Boolean) {
        if (isNew) {
            App.api.createReturn(request)
        } else {
            App.api.updateReturn(request)
        }
    }
}
