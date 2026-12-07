package com.example.shop.ui

import com.example.shop.App

class LeaveDialog {
    fun submit(request: Any, isNew: Boolean) {
        if (isNew) {
            App.api.createLeave(request)
        } else {
            App.api.updateLeave(request)
        }
    }
}
