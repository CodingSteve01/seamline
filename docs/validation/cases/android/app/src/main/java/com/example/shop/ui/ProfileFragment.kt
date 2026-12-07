package com.example.shop.ui


class ProfileFragment(private val viewModel: ProfileViewModel) {
    fun onSave() {
        viewModel.save()
    }
}

class ProfileViewModel {
    fun save() = Unit
}
