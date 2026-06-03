from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CarInfo(BaseModel):
    id: Optional[int] = Field(None, description="主键ID")
    car_brand_id: Optional[int] = Field(None, description="关联car_brand表的ID")
    reference_link: Optional[str] = Field(None, description="参考链接")
    webpage_title: Optional[str] = Field(None, description="网页标题")
    webpage_content: Optional[str] = Field(None, description="网页内容")
    base_params_model_name: Optional[str] = Field(
        None, max_length=200, description="车型名称"
    )
    base_params_dealer_price: Optional[str] = Field(
        None, max_length=50, description="经销商报价"
    )
    base_params_manufacturer_price: Optional[str] = Field(
        None, max_length=50, description="厂商指导价(元)"
    )
    base_params_manufacturer: Optional[str] = Field(
        None, max_length=100, description="厂商"
    )
    base_params_level: Optional[str] = Field(None, max_length=50, description="级别")
    base_params_energy_type: Optional[str] = Field(
        None, max_length=50, description="能源类型"
    )
    base_params_emission_standard: Optional[str] = Field(
        None, max_length=50, description="环保标准"
    )
    base_params_launch_time: Optional[str] = Field(
        None, max_length=20, description="上市时间"
    )
    base_params_max_power: Optional[str] = Field(
        None, max_length=20, description="最大功率(kW)"
    )
    base_params_max_torque: Optional[str] = Field(
        None, max_length=20, description="最大扭矩(N·m)"
    )
    base_params_transmission: Optional[str] = Field(
        None, max_length=100, description="变速箱"
    )
    base_params_body_structure: Optional[str] = Field(
        None, max_length=100, description="车身结构"
    )
    base_params_engine: Optional[str] = Field(
        None, max_length=100, description="发动机"
    )
    base_params_dimensions: Optional[str] = Field(
        None, max_length=50, description="长*宽*高(mm)"
    )
    base_params_acceleration_0_100: Optional[str] = Field(
        None, max_length=20, description="官方0-100km/h加速(s)"
    )
    base_params_max_speed: Optional[str] = Field(
        None, max_length=20, description="最高车速(km/h)"
    )
    base_params_wltc_consumption: Optional[str] = Field(
        None, max_length=20, description="WLTC综合油耗(L/100km)"
    )
    base_params_warranty: Optional[str] = Field(
        None, max_length=100, description="整车质保"
    )
    base_params_curb_weight: Optional[str] = Field(
        None, max_length=20, description="整备质量(kg)"
    )
    base_params_max_gross_weight: Optional[str] = Field(
        None, max_length=20, description="最大满载质量(kg)"
    )
    body_length: Optional[str] = Field(None, max_length=20, description="长度(mm)")
    body_width: Optional[str] = Field(None, max_length=20, description="宽度(mm)")
    body_height: Optional[str] = Field(None, max_length=20, description="高度(mm)")
    body_wheelbase: Optional[str] = Field(None, max_length=20, description="轴距(mm)")
    body_front_track: Optional[str] = Field(
        None, max_length=20, description="前轮距(mm)"
    )
    body_rear_track: Optional[str] = Field(
        None, max_length=20, description="后轮距(mm)"
    )
    body_approach_angle: Optional[str] = Field(
        None, max_length=20, description="接近角(°)"
    )
    body_departure_angle: Optional[str] = Field(
        None, max_length=20, description="离去角(°)"
    )
    body_structure: Optional[str] = Field(None, max_length=100, description="车身结构")
    body_door_opening_method: Optional[str] = Field(
        None, max_length=50, description="车门开启方式"
    )
    body_door_count: Optional[str] = Field(
        None, max_length=20, description="车门数(个)"
    )
    body_seat_count: Optional[str] = Field(
        None, max_length=20, description="座位数(个)"
    )
    body_tank_capacity: Optional[str] = Field(
        None, max_length=20, description="油箱容积(L)"
    )
    body_trunk_capacity: Optional[str] = Field(
        None, max_length=20, description="后备厢容积(L)"
    )
    body_drag_coefficient: Optional[str] = Field(
        None, max_length=20, description="风阻系数(Cd)"
    )
    engine_model: Optional[str] = Field(None, max_length=100, description="发动机型号")
    engine_displacement_ml: Optional[str] = Field(
        None, max_length=100, description="排量(mL)"
    )
    engine_displacement_l: Optional[str] = Field(
        None, max_length=100, description="排量(L)"
    )
    engine_induction: Optional[str] = Field(None, max_length=50, description="进气形式")
    engine_layout: Optional[str] = Field(None, max_length=50, description="发动机布局")
    engine_cylinder_arrangement: Optional[str] = Field(
        None, max_length=50, description="气缸排列形式"
    )
    engine_cylinder_count: Optional[str] = Field(
        None, max_length=50, description="气缸数(个)"
    )
    engine_valves_per_cylinder: Optional[str] = Field(
        None, max_length=20, description="每缸气门数(个)"
    )
    engine_valve_train: Optional[str] = Field(
        None, max_length=50, description="配气机构"
    )
    engine_max_horsepower: Optional[str] = Field(
        None, max_length=20, description="最大马力(Ps)"
    )
    engine_max_power_kw: Optional[str] = Field(
        None, max_length=20, description="最大功率(kW)"
    )
    engine_max_power_rpm: Optional[str] = Field(
        None, max_length=100, description="最大功率转速(rpm)"
    )
    engine_max_torque_nm: Optional[str] = Field(
        None, max_length=20, description="最大扭矩(N·m)"
    )
    engine_max_torque_rpm: Optional[str] = Field(
        None, max_length=100, description="最大扭矩转速(rpm)"
    )
    engine_max_net_power: Optional[str] = Field(
        None, max_length=20, description="最大净功率(kW)"
    )
    engine_fuel_type: Optional[str] = Field(None, max_length=50, description="能源类型")
    engine_fuel_grade: Optional[str] = Field(
        None, max_length=50, description="燃油标号"
    )
    engine_fuel_injection: Optional[str] = Field(
        None, max_length=50, description="供油方式"
    )
    engine_cylinder_head_material: Optional[str] = Field(
        None, max_length=50, description="缸盖材料"
    )
    engine_cylinder_block_material: Optional[str] = Field(
        None, max_length=50, description="缸体材料"
    )
    engine_emission_standard: Optional[str] = Field(
        None, max_length=50, description="环保标准"
    )
    transmission_short_name: Optional[str] = Field(
        None, max_length=100, description="简称"
    )
    transmission_gear_count: Optional[str] = Field(
        None, max_length=20, description="挡位个数"
    )
    transmission_type: Optional[str] = Field(
        None, max_length=100, description="变速箱类型"
    )
    chassis_drive_mode: Optional[str] = Field(
        None, max_length=100, description="驱动方式"
    )
    chassis_front_suspension: Optional[str] = Field(
        None, max_length=100, description="前悬架类型"
    )
    chassis_rear_suspension: Optional[str] = Field(
        None, max_length=100, description="后悬架类型"
    )
    chassis_steering_type: Optional[str] = Field(
        None, max_length=100, description="助力类型"
    )
    chassis_body_structure: Optional[str] = Field(
        None, max_length=50, description="车体结构"
    )
    wheels_front_brake_type: Optional[str] = Field(
        None, max_length=100, description="前制动器类型"
    )
    wheels_rear_brake_type: Optional[str] = Field(
        None, max_length=100, description="后制动器类型"
    )
    wheels_parking_brake_type: Optional[str] = Field(
        None, max_length=100, description="驻车制动类型"
    )
    wheels_front_tire_spec: Optional[str] = Field(
        None, max_length=50, description="前轮胎规格"
    )
    wheels_rear_tire_spec: Optional[str] = Field(
        None, max_length=50, description="后轮胎规格"
    )
    wheels_spare_tire_spec: Optional[str] = Field(
        None, max_length=50, description="备胎规格"
    )
    passive_safety_airbags: Optional[str] = Field(
        None, max_length=100, description="主/副驾驶座安全气囊"
    )
    passive_safety_side_airbags: Optional[str] = Field(
        None, max_length=100, description="前/后排侧气囊"
    )
    passive_safety_curtain_airbags: Optional[str] = Field(
        None, max_length=100, description="前/后排头部气囊(气帘)"
    )
    active_safety_abs: Optional[bool] = Field(None, description="ABS防抱死")
    active_safety_ebd_cbc: Optional[bool] = Field(
        None, description="制动力分配(EBD/CBC等)"
    )
    active_safety_brake_assist: Optional[bool] = Field(
        None, description="刹车辅助(EBA/BAS/BA等)"
    )
    active_safety_traction_control: Optional[bool] = Field(
        None, description="牵引力控制(ASR/TCS/TRC等)"
    )
    active_safety_esp: Optional[bool] = Field(
        None, description="车身稳定控制(ESC/ESP/DSC等)"
    )
    active_safety_tire_pressure_monitor: Optional[str] = Field(
        None, max_length=100, description="胎压监测功能"
    )
    active_safety_seat_belt_reminder: Optional[str] = Field(
        None, max_length=100, description="安全带未系提醒"
    )
    active_safety_isofix: Optional[bool] = Field(None, description="ISOFIX儿童座椅接口")
    active_safety_lane_departure_warning: Optional[bool] = Field(
        None, description="车道偏离预警系统"
    )
    active_safety_active_brake_system: Optional[bool] = Field(
        None, description="主动刹车/主动安全系统"
    )
    active_safety_fatigue_driving_warning: Optional[bool] = Field(
        None, description="疲劳驾驶提示"
    )
    active_safety_forward_collision_warning: Optional[bool] = Field(
        None, description="前方碰撞预警"
    )
    active_safety_road_rescue_call: Optional[bool] = Field(
        None, description="道路救援呼叫"
    )
    driving_control_drive_mode_switch: Optional[str] = Field(
        None, max_length=100, description="驾驶模式切换"
    )
    driving_control_engine_start_stop: Optional[bool] = Field(
        None, description="发动机启停技术"
    )
    driving_control_auto_hold: Optional[bool] = Field(None, description="自动驻车")
    driving_control_hill_start_assist: Optional[bool] = Field(
        None, description="上坡辅助"
    )
    driving_hardware_parking_radar: Optional[str] = Field(
        None, max_length=100, description="前/后驻车雷达"
    )
    driving_hardware_driving_assist_camera: Optional[str] = Field(
        None, max_length=100, description="驾驶辅助影像"
    )
    driving_function_cruise_control: Optional[str] = Field(
        None, max_length=100, description="巡航系统"
    )
    driving_function_assisted_driving_system: Optional[str] = Field(
        None, max_length=100, description="辅助驾驶系统"
    )
    driving_function_assisted_driving_level: Optional[str] = Field(
        None, max_length=50, description="辅助驾驶等级"
    )
    driving_function_rear_cross_traffic_alert: Optional[bool] = Field(
        None, description="倒车车侧预警系统"
    )
    driving_function_satellite_navigation: Optional[bool] = Field(
        None, description="卫星导航系统"
    )
    driving_function_navigation_road_condition: Optional[bool] = Field(
        None, description="导航路况信息显示"
    )
    driving_function_map_brand: Optional[str] = Field(
        None, max_length=50, description="地图品牌"
    )
    driving_function_blind_spot_monitor: Optional[bool] = Field(
        None, description="并线辅助"
    )
    driving_function_lane_keep_assist: Optional[bool] = Field(
        None, description="车道保持辅助系统"
    )
    exterior_theft_appearance_kit: Optional[str] = Field(
        None, max_length=100, description="外观套件"
    )
    exterior_theft_wheel_material: Optional[str] = Field(
        None, max_length=100, description="轮圈材质"
    )
    exterior_theft_power_trunk: Optional[bool] = Field(None, description="电动后备厢")
    exterior_theft_sensing_trunk: Optional[bool] = Field(None, description="感应后备厢")
    exterior_theft_engine_electronic_theft: Optional[bool] = Field(
        None, description="发动机电子防盗"
    )
    exterior_theft_central_locking: Optional[bool] = Field(
        None, description="车内中控锁"
    )
    exterior_theft_key_type: Optional[str] = Field(
        None, max_length=100, description="钥匙类型"
    )
    exterior_theft_keyless_start: Optional[bool] = Field(
        None, description="无钥匙启动系统"
    )
    exterior_theft_keyless_entry: Optional[bool] = Field(
        None, description="无钥匙进入功能"
    )
    exterior_theft_remote_start_function: Optional[bool] = Field(
        None, description="远程启动功能"
    )
    exterior_lights_low_beam_type: Optional[str] = Field(
        None, max_length=100, description="近光灯光源"
    )
    exterior_lights_high_beam_type: Optional[str] = Field(
        None, max_length=100, description="远光灯光源"
    )
    exterior_lights_led_daytime_running_light: Optional[bool] = Field(
        None, description="LED日间行车灯"
    )
    exterior_lights_adaptive_headlights: Optional[bool] = Field(
        None, description="自适应远近光"
    )
    exterior_lights_auto_headlights: Optional[bool] = Field(
        None, description="自动头灯"
    )
    exterior_lights_front_fog_lights: Optional[bool] = Field(
        None, description="车前雾灯"
    )
    exterior_lights_headlight_height_adjustment: Optional[bool] = Field(
        None, description="大灯高度可调"
    )
    exterior_lights_headlight_delay_off: Optional[bool] = Field(
        None, description="大灯延时关闭"
    )
    sunroof_glass_sunroof_type: Optional[str] = Field(
        None, max_length=100, description="天窗类型"
    )
    sunroof_glass_window_control: Optional[str] = Field(
        None, max_length=100, description="前/后电动车窗"
    )
    sunroof_glass_window_one_touch_down: Optional[bool] = Field(
        None, description="车窗一键升降功能"
    )
    sunroof_glass_window_pinch_protection: Optional[bool] = Field(
        None, description="车窗防夹手功能"
    )
    sunroof_glass_vanity_mirror: Optional[bool] = Field(None, description="车内化妆镜")
    sunroof_glass_rear_wiper: Optional[bool] = Field(None, description="后雨刷")
    sunroof_glass_rain_sensing_wipers: Optional[bool] = Field(
        None, description="感应雨刷功能"
    )
    exterior_mirror_function: Optional[str] = Field(
        None, max_length=200, description="外后视镜功能"
    )
    screen_system_central_control_screen: Optional[str] = Field(
        None, max_length=100, description="中控彩色屏幕"
    )
    screen_system_screen_size: Optional[str] = Field(
        None, max_length=50, description="中控屏幕尺寸"
    )
    screen_system_bluetooth_phone: Optional[bool] = Field(
        None, description="蓝牙/车载电话"
    )
    screen_system_phone_mapping: Optional[str] = Field(
        None, max_length=100, description="手机互联/映射"
    )
    screen_system_voice_control_system: Optional[bool] = Field(
        None, description="语音识别控制系统"
    )
    screen_system_voice_region_wakeup: Optional[bool] = Field(
        None, description="语音分区域唤醒识别"
    )
    screen_system_car_intelligent_system: Optional[str] = Field(
        None, max_length=100, description="车载智能系统"
    )
    intelligent_config_connected_vehicle: Optional[bool] = Field(
        None, description="车联网"
    )
    intelligent_config_4g_5g_network: Optional[bool] = Field(
        None, description="4G/5G网络"
    )
    intelligent_config_ota_upgrade: Optional[bool] = Field(None, description="OTA升级")
    intelligent_config_remote_app_function: Optional[bool] = Field(
        None, description="手机APP远程功能"
    )
    steering_rearview_wheel_material: Optional[str] = Field(
        None, max_length=100, description="方向盘材质"
    )
    steering_rearview_wheel_adjustment: Optional[str] = Field(
        None, max_length=100, description="方向盘位置调节"
    )
    steering_rearview_shift_form: Optional[str] = Field(
        None, max_length=100, description="换挡形式"
    )
    steering_rearview_multifunction_steering_wheel: Optional[bool] = Field(
        None, description="多功能方向盘"
    )
    steering_rearview_paddle_shifters: Optional[bool] = Field(
        None, description="方向盘换挡拨片"
    )
    steering_rearview_wheel_heating: Optional[bool] = Field(
        None, description="方向盘加热"
    )
    steering_rearview_wheel_memory: Optional[bool] = Field(
        None, description="方向盘记忆"
    )
    steering_rearview_instrument_cluster_screen: Optional[str] = Field(
        None, max_length=100, description="行车电脑显示屏幕"
    )
    steering_rearview_full_lcd_instrument_panel: Optional[bool] = Field(
        None, description="全液晶仪表盘"
    )
    steering_rearview_instrument_panel_size: Optional[str] = Field(
        None, max_length=50, description="液晶仪表尺寸"
    )
    steering_rearview_interior_rearview_mirror_function: Optional[str] = Field(
        None, max_length=100, description="内后视镜功能"
    )
    steering_rearview_etc_device: Optional[bool] = Field(None, description="ETC装置")
    interior_charging_multimedia_charging_interface: Optional[str] = Field(
        None, max_length=100, description="多媒体/充电接口"
    )
    interior_charging_usb_type_c_count: Optional[str] = Field(
        None, max_length=50, description="USB/Type-C接口数量"
    )
    interior_charging_wireless_charging: Optional[bool] = Field(
        None, description="手机无线充电功能"
    )
    seat_config_seat_material: Optional[str] = Field(
        None, max_length=100, description="座椅材质"
    )
    seat_config_sport_style_seats: Optional[bool] = Field(
        None, description="运动风格座椅"
    )
    seat_config_driver_seat_adjustment: Optional[str] = Field(
        None, max_length=200, description="主座椅调节方式"
    )
    seat_config_passenger_seat_adjustment: Optional[str] = Field(
        None, max_length=200, description="副座椅调节方式"
    )
    seat_config_driver_passenger_electric_adjustment: Optional[str] = Field(
        None, max_length=100, description="主/副驾驶座电动调节"
    )
    seat_config_front_seat_features: Optional[str] = Field(
        None, max_length=200, description="前排座椅功能"
    )
    seat_config_electric_seat_memory: Optional[bool] = Field(
        None, description="电动座椅记忆功能"
    )
    seat_config_rear_passenger_seat_adjustment_button: Optional[bool] = Field(
        None, description="副驾驶位后排可调节按钮"
    )
    seat_config_second_row_seat_adjustment: Optional[str] = Field(
        None, max_length=100, description="第二排座椅调节"
    )
    seat_config_rear_seat_folding_form: Optional[str] = Field(
        None, max_length=100, description="后排座椅放倒形式"
    )
    seat_config_front_center_armrest: Optional[bool] = Field(
        None, description="前中央扶手"
    )
    seat_config_rear_center_armrest: Optional[bool] = Field(
        None, description="后中央扶手"
    )
    audio_interior_lighting_speaker_brand: Optional[str] = Field(
        None, max_length=100, description="扬声器品牌名称"
    )
    audio_interior_lighting_speaker_count: Optional[str] = Field(
        None, max_length=50, description="扬声器数量"
    )
    audio_interior_lighting_ambient_lighting: Optional[bool] = Field(
        None, description="车内环境氛围灯"
    )
    ac_refrigerator_air_conditioning_control: Optional[str] = Field(
        None, max_length=100, description="空调温度控制方式"
    )
    ac_refrigerator_rear_independent_ac: Optional[bool] = Field(
        None, description="后排独立空调"
    )
    ac_refrigerator_rear_ventilation_outlets: Optional[bool] = Field(
        None, description="后座出风口"
    )
    ac_refrigerator_temperature_zone_control: Optional[bool] = Field(
        None, description="温度分区控制"
    )
    ac_refrigerator_air_purifier: Optional[bool] = Field(
        None, description="车载空气净化器"
    )
    ac_refrigerator_pm25_filter: Optional[bool] = Field(
        None, description="车内PM2.5过滤装置"
    )
    color_exterior_colors: Optional[str] = Field(None, description="外观颜色")
    color_interior_colors: Optional[str] = Field(None, description="内饰颜色")
    optional_packages_flywing_spoiler: Optional[str] = Field(
        None, max_length=100, description="菲扬式尾翼"
    )
    created_at: Optional[datetime] = Field(None, description="创建时间")

    class Config:
        from_attributes = True
        json_encoders = {datetime: lambda dt: dt.isoformat() if dt else None}
