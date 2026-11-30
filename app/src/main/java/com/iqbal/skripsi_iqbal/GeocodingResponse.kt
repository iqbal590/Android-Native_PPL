package com.iqbal.skripsi_iqbal

import com.google.gson.annotations.SerializedName

data class GeocodingResponse(
    @SerializedName("display_name")
    val displayName: String?
)
