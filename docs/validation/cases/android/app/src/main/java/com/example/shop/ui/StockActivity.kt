package com.example.shop.ui

import com.example.shop.data.DbHelper

class StockActivity(private val helper: DbHelper) {
    fun load(): List<String> = helper.readableDatabase.rawQuery("SELECT * FROM stock", null)
}
