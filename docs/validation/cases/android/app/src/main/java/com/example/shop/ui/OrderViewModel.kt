package com.example.shop.ui

import com.example.shop.data.DbHelper

class OrderViewModel(private val helper: DbHelper) {
    fun start(code: String) = helper.insertScan(code)
}
