package com.example.shop.data


class DbHelper {
    val writableDatabase: Database = Database()
    val readableDatabase: Database = Database()
    fun insertEvent(pin: String) = writableDatabase.execSQL("INSERT INTO actions VALUES (?)")
    fun cacheToken(id: String) = writableDatabase.execSQL("UPDATE dongle SET id = ?")
}
