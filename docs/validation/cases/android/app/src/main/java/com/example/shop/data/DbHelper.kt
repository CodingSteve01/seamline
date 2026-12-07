package com.example.shop.data


class DbHelper {
    val writableDatabase: Database = Database()
    val readableDatabase: Database = Database()
    fun insertScan(code: String) = writableDatabase.execSQL("INSERT INTO scans VALUES (?)")
    fun cacheToken(id: String) = writableDatabase.execSQL("UPDATE device SET id = ?")
}
