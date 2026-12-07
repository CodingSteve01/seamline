package com.example.shop.ui


class GalleryFragment {
    private val scrollState = ScrollState()
    fun onPause() {
        scrollState.save()
    }
}

class ScrollState {
    fun save() = Unit
}
