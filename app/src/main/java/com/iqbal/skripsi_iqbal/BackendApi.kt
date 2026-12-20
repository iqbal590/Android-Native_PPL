package com.iqbal.skripsi_iqbal

import com.google.gson.annotations.SerializedName
import retrofit2.Call
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

data class DeviceStatusResponse(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("relay_state") val relayState: String,
    @SerializedName("is_active") val isActive: Boolean,
    @SerializedName("last_seen") val lastSeen: String?,
    @SerializedName("latest_telemetry") val latestTelemetry: LatestTelemetryDto?
)

data class LatestTelemetryDto(
    @SerializedName("vibration_raw") val vibrationRaw: Int,
    @SerializedName("vibration_detected") val vibrationDetected: Boolean,
    @SerializedName("battery_mv") val batteryMv: Int,
    @SerializedName("rssi_dbm") val rssiDbm: Int,
    @SerializedName("latitude") val latitude: Double,
    @SerializedName("longitude") val longitude: Double,
    @SerializedName("engine_state") val engineState: String
)

data class AiAnalyzeRequestDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("window_minutes") val windowMinutes: Int = 15
)

data class AiAnalyzeResponseDto(
    @SerializedName("analysis_id") val analysisId: Int,
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("risk_level") val riskLevel: String,
    @SerializedName("anomaly_detected") val anomalyDetected: Boolean,
    @SerializedName("explanation") val explanation: String,
    @SerializedName("recommended_action") val recommendedAction: String,
    @SerializedName("confidence") val confidence: Double,
    @SerializedName("requires_human_confirmation") val requiresHumanConfirmation: Boolean,
    @SerializedName("human_decision") val humanDecision: String,
    @SerializedName("ai_provider") val aiProvider: String
)

data class HumanDecisionRequestDto(
    @SerializedName("decision") val decision: String,
    @SerializedName("note") val note: String? = null
)

interface BackendApi {
    @GET("api/v1/iot/devices/{deviceId}/status")
    fun getDeviceStatus(@Path("deviceId") deviceId: String): Call<DeviceStatusResponse>

    @POST("api/v1/ai/analyze-sensor")
    fun analyzeSensor(@Body request: AiAnalyzeRequestDto): Call<AiAnalyzeResponseDto>

    @POST("api/v1/ai/decisions/{analysisId}/confirm")
    fun confirmDecision(
        @Path("analysisId") analysisId: Int,
        @Body request: HumanDecisionRequestDto
    ): Call<Map<String, Any>>
}
