package com.example.shop.data


class Database {
    fun execSQL(sql: String) = Unit
    fun rawQuery(sql: String, args: Array<String>?): List<String> = emptyList()
}
