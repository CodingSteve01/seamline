package com.example.shop.ui


class SearchFragment {
    private val filterRepo = SelectionHolder()
    fun onChecked(ids: List<Long>) {
        filterRepo.updateSelection(ids)
    }
}

class SelectionHolder {
    fun updateSelection(ids: List<Long>) = Unit
}
