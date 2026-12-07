package com.example.shop.ui

import com.example.shop.data.DbHelper

class LegacyFragment(private val helper: DbHelper) {
    fun reset() = helper.cacheToken("")
}
