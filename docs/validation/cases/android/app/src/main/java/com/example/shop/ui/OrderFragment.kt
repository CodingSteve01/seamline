package com.example.shop.ui

import com.example.shop.data.DbHelper

class OrderFragment(private val helper: DbHelper) {
    fun clear() {
        helper.writableDatabase.execSQL("DELETE FROM orders")
    }
}
