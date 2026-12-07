package com.example.shop.data


class OrderDao(private val helper: DbHelper) {
    fun purge() = helper.writableDatabase.execSQL("DELETE FROM orders")
}
