from pydantic import BaseModel, Field


class BasicParameters(BaseModel):
    model_name: str = Field(..., description="车型名称")
    manufacturer_price: str = Field(..., description="厂商指导价(元)")
    dealer_price: str = Field(..., description="经销商报价")
    manufacturer: str = Field(..., description="厂商")
    level: str = Field(..., description="级别")
    energy_type: str = Field(..., description="能源类型")
    emission_standard: str = Field(..., description="环保标准")
    launch_time: str = Field(..., description="上市时间")
    max_power: str = Field(..., description="最大功率(kW)")
    max_torque: str = Field(..., description="最大扭矩(N·m)")
    transmission: str = Field(..., description="变速箱")
    body_structure: str = Field(..., description="车身结构")
    engine: str = Field(..., description="发动机")
    dimensions: str = Field(..., description="长*宽*高(mm)")
    acceleration_0_100: str = Field(..., description="官方0-100km/h加速(s)")
    max_speed: str = Field(..., description="最高车速(km/h)")
    fuel_consumption: str = Field(..., description="WLTC综合油耗(L/100km)")
    warranty: str = Field(..., description="整车质保")
    curb_weight: str = Field(..., description="整备质量(kg)")
    max_laden_weight: str = Field(..., description="最大满载质量(kg)")


class CarBody(BaseModel):
    length: str = Field(..., description="长度(mm)")
    width: str = Field(..., description="宽度(mm)")
    height: str = Field(..., description="高度(mm)")
    wheelbase: str = Field(..., description="轴距(mm)")
    front_track: str = Field(..., description="前轮距(mm)")
    rear_track: str = Field(..., description="后轮距(mm)")
    approach_angle: str = Field(..., description="接近角(°)")
    departure_angle: str = Field(..., description="离去角(°)")
    body_structure: str = Field(..., description="车身结构")
    door_opening_method: str = Field(..., description="车门开启方式")
    door_count: str = Field(..., description="车门数(个)")
    seat_count: str = Field(..., description="座位数(个)")
    fuel_tank_capacity: str = Field(..., description="油箱容积(L)")
    trunk_capacity: str = Field(..., description="后备厢容积(L)")
    drag_coefficient: str = Field(..., description="风阻系数(Cd)")


class Engine(BaseModel):
    engine_model: str = Field(..., description="发动机型号")
    displacement_ml: str = Field(..., description="排量(mL)")
    displacement_l: str = Field(..., description="排量(L)")
    intake_form: str = Field(..., description="进气形式")
    engine_layout: str = Field(..., description="发动机布局")
    cylinder_arrangement: str = Field(..., description="气缸排列形式")
    cylinder_count: str = Field(..., description="气缸数(个)")
    valves_per_cylinder: str = Field(..., description="每缸气门数(个)")
    valve_mechanism: str = Field(..., description="配气机构")
    max_horsepower: str = Field(..., description="最大马力(Ps)")
    max_power: str = Field(..., description="最大功率(kW)")
    max_power_rpm: str = Field(..., description="最大功率转速(rpm)")
    max_torque: str = Field(..., description="最大扭矩(N·m)")
    max_torque_rpm: str = Field(..., description="最大扭矩转速(rpm)")
    max_net_power: str = Field(..., description="最大净功率(kW)")
    energy_type: str = Field(..., description="能源类型")
    fuel_grade: str = Field(..., description="燃油标号")
    fuel_supply_method: str = Field(..., description="供油方式")
    cylinder_head_material: str = Field(..., description="缸盖材料")
    cylinder_block_material: str = Field(..., description="缸体材料")
    emission_standard: str = Field(..., description="环保标准")


class Transmission(BaseModel):
    abbreviation: str = Field(..., description="简称")
    gear_count: str = Field(..., description="挡位个数")
    transmission_type: str = Field(..., description="变速箱类型")


class ChassisAndSteering(BaseModel):
    drive_type: str = Field(..., description="驱动方式")
    front_suspension: str = Field(..., description="前悬架类型")
    rear_suspension: str = Field(..., description="后悬架类型")
    steering_assist_type: str = Field(..., description="助力类型")
    body_structure: str = Field(..., description="车体结构")


class WheelsAndBrakes(BaseModel):
    front_brake_type: str = Field(..., description="前制动器类型")
    rear_brake_type: str = Field(..., description="后制动器类型")
    parking_brake_type: str = Field(..., description="驻车制动类型")
    front_tire_spec: str = Field(..., description="前轮胎规格")
    rear_tire_spec: str = Field(..., description="后轮胎规格")
    spare_tire_spec: str = Field(..., description="备胎规格")


class PassiveSafety(BaseModel):
    driver_passenger_airbags: str = Field(..., description="主/副驾驶座安全气囊")
    side_airbags: str = Field(..., description="前/后排侧气囊")
    head_airbags: str = Field(..., description="前/后排头部气囊(气帘)")


class ActiveSafety(BaseModel):
    abs: str = Field(..., description="ABS防抱死")
    brake_force_distribution: str = Field(..., description="制动力分配(EBD/CBC等)")
    brake_assist: str = Field(..., description="刹车辅助(EBA/BAS/BA等)")
    traction_control: str = Field(..., description="牵引力控制(ASR/TCS/TRC等)")
    stability_control: str = Field(..., description="车身稳定控制(ESC/ESP/DSC等)")
    tire_pressure_monitoring: str = Field(..., description="胎压监测功能")
    seatbelt_reminder: str = Field(..., description="安全带未系提醒")
    isofix_interface: str = Field(..., description="ISOFIX儿童座椅接口")
    lane_departure_warning: str = Field(..., description="车道偏离预警系统")
    active_braking_system: str = Field(..., description="主动刹车/主动安全系统")
    fatigue_driving_reminder: str = Field(..., description="疲劳驾驶提示")
    forward_collision_warning: str = Field(..., description="前方碰撞预警")
    roadside_assistance: str = Field(..., description="道路救援呼叫")


class DrivingControl(BaseModel):
    driving_mode_switch: str = Field(..., description="驾驶模式切换")
    engine_start_stop: str = Field(..., description="发动机启停技术")
    auto_hold: str = Field(..., description="自动驻车")
    hill_start_assist: str = Field(..., description="上坡辅助")


class DrivingHardware(BaseModel):
    parking_radar: str = Field(..., description="前/后驻车雷达")
    driving_assist_camera: str = Field(..., description="驾驶辅助影像")


class DrivingFunction(BaseModel):
    cruise_control: str = Field(..., description="巡航系统")
    assist_driving_system: str = Field(..., description="辅助驾驶系统")
    assist_driving_level: str = Field(..., description="辅助驾驶等级")
    rear_cross_traffic_alert: str = Field(..., description="倒车车侧预警系统")
    satellite_navigation: str = Field(..., description="卫星导航系统")
    navigation_traffic_info: str = Field(..., description="导航路况信息显示")
    map_brand: str = Field(..., description="地图品牌")
    blind_spot_assist: str = Field(..., description="并线辅助")
    lane_keeping_assist: str = Field(..., description="车道保持辅助系统")


class ExteriorAndSecurity(BaseModel):
    exterior_package: str = Field(..., description="外观套件")
    wheel_material: str = Field(..., description="轮圈材质")
    electric_tailgate: str = Field(..., description="电动后备厢")
    inductive_tailgate: str = Field(..., description="感应后备厢")
    engine_anti_theft: str = Field(..., description="发动机电子防盗")
    central_locking: str = Field(..., description="车内中控锁")
    key_type: str = Field(..., description="钥匙类型")
    keyless_start: str = Field(..., description="无钥匙启动系统")
    keyless_entry: str = Field(..., description="无钥匙进入功能")
    remote_start: str = Field(..., description="远程启动功能")


class ExteriorLighting(BaseModel):
    low_beam_source: str = Field(..., description="近光灯光源")
    high_beam_source: str = Field(..., description="远光灯光源")
    led_drl: str = Field(..., description="LED日间行车灯")
    adaptive_headlights: str = Field(..., description="自适应远近光")
    auto_headlights: str = Field(..., description="自动头灯")
    front_fog_lights: str = Field(..., description="车前雾灯")
    headlight_height_adjustment: str = Field(..., description="大灯高度可调")
    headlight_delay_off: str = Field(..., description="大灯延时关闭")


class SunroofAndGlass(BaseModel):
    sunroof_type: str = Field(..., description="天窗类型")
    electric_windows: str = Field(..., description="前/后电动车窗")
    one_touch_window: str = Field(..., description="车窗一键升降功能")
    anti_pinch_window: str = Field(..., description="车窗防夹手功能")
    vanity_mirror: str = Field(..., description="车内化妆镜")
    rear_wiper: str = Field(..., description="后雨刷")
    rain_sensing_wipers: str = Field(..., description="感应雨刷功能")


class ExteriorMirror(BaseModel):
    exterior_mirror_function: str = Field(..., description="外后视镜功能")


class ScreenAndSystem(BaseModel):
    central_color_screen: str = Field(..., description="中控彩色屏幕")
    central_screen_size: str = Field(..., description="中控屏幕尺寸")
    bluetooth_phone: str = Field(..., description="蓝牙/车载电话")
    phone_connectivity: str = Field(..., description="手机互联/映射")
    voice_recognition: str = Field(..., description="语音识别控制系统")
    voice_zone_recognition: str = Field(..., description="语音分区域唤醒识别")
    intelligent_system: str = Field(..., description="车载智能系统")


class SmartConfiguration(BaseModel):
    car_networking: str = Field(..., description="车联网")
    network_4g_5g: str = Field(..., description="4G/5G网络")
    ota_upgrade: str = Field(..., description="OTA升级")
    mobile_app_remote: str = Field(..., description="手机APP远程功能")


class SteeringWheelAndMirror(BaseModel):
    steering_wheel_material: str = Field(..., description="方向盘材质")
    steering_wheel_adjustment: str = Field(..., description="方向盘位置调节")
    gear_shift_form: str = Field(..., description="换挡形式")
    multifunction_steering_wheel: str = Field(..., description="多功能方向盘")
    steering_wheel_paddles: str = Field(..., description="方向盘换挡拨片")
    steering_wheel_heating: str = Field(..., description="方向盘加热")
    steering_wheel_memory: str = Field(..., description="方向盘记忆")
    trip_computer_display: str = Field(..., description="行车电脑显示屏幕")
    digital_instrument_cluster: str = Field(..., description="全液晶仪表盘")
    instrument_cluster_size: str = Field(..., description="液晶仪表尺寸")
    interior_mirror_function: str = Field(..., description="内后视镜功能")
    etc_device: str = Field(..., description="ETC装置")


class InteriorCharging(BaseModel):
    multimedia_charging_port: str = Field(..., description="多媒体/充电接口")
    usb_port_count: str = Field(..., description="USB/Type-C接口数量")
    wireless_charging: str = Field(..., description="手机无线充电功能")


class SeatConfiguration(BaseModel):
    seat_material: str = Field(..., description="座椅材质")
    sport_seats: str = Field(..., description="运动风格座椅")
    driver_seat_adjustment: str = Field(..., description="主座椅调节方式")
    passenger_seat_adjustment: str = Field(..., description="副座椅调节方式")
    electric_seat_adjustment: str = Field(..., description="主/副驾驶座电动调节")
    front_seat_function: str = Field(..., description="前排座椅功能")
    electric_seat_memory: str = Field(..., description="电动座椅记忆功能")
    rear_seat_adjustment_button: str = Field(..., description="副驾驶位后排可调节按钮")
    second_row_seat_adjustment: str = Field(..., description="第二排座椅调节")
    rear_seat_folding: str = Field(..., description="后排座椅放倒形式")
    center_armrest: str = Field(..., description="前/后中央扶手")
    rear_cup_holder: str = Field(..., description="后排杯架")


class AudioAndLighting(BaseModel):
    speaker_brand: str = Field(..., description="扬声器品牌名称")
    speaker_count: str = Field(..., description="扬声器数量")
    ambient_lighting: str = Field(..., description="车内环境氛围灯")


class AirConditioningAndRefrigerator(BaseModel):
    ac_temperature_control: str = Field(..., description="空调温度控制方式")
    rear_independent_ac: str = Field(..., description="后排独立空调")
    rear_air_outlet: str = Field(..., description="后座出风口")
    temperature_zone_control: str = Field(..., description="温度分区控制")
    air_purifier: str = Field(..., description="车载空气净化器")
    pm25_filter: str = Field(..., description="车内PM2.5过滤装置")


class PersonalizationColor(BaseModel):
    exterior_color: str = Field(..., description="外观颜色")
    interior_color: str = Field(..., description="内饰颜色")


class OptionalPackage(BaseModel):
    spoiler: str = Field(..., description="菲扬式尾翼")


class CarConfiguration(BaseModel):
    basic_parameters: BasicParameters = Field(..., description="基本参数")
    car_body: CarBody = Field(..., description="车身")
    engine: Engine = Field(..., description="发动机")
    transmission: Transmission = Field(..., description="变速箱")
    chassis_steering: ChassisAndSteering = Field(..., description="底盘转向")
    wheels_brakes: WheelsAndBrakes = Field(..., description="车轮制动")
    passive_safety: PassiveSafety = Field(..., description="被动安全")
    active_safety: ActiveSafety = Field(..., description="主动安全")
    driving_control: DrivingControl = Field(..., description="驾驶操控")
    driving_hardware: DrivingHardware = Field(..., description="驾驶硬件")
    driving_function: DrivingFunction = Field(..., description="驾驶功能")
    exterior_security: ExteriorAndSecurity = Field(..., description="外观/防盗")
    exterior_lighting: ExteriorLighting = Field(..., description="车外灯光")
    sunroof_glass: SunroofAndGlass = Field(..., description="天窗/玻璃")
    exterior_mirror: ExteriorMirror = Field(..., description="外后视镜")
    screen_system: ScreenAndSystem = Field(..., description="屏幕/系统")
    smart_configuration: SmartConfiguration = Field(..., description="智能化配置")
    steering_wheel_mirror: SteeringWheelAndMirror = Field(
        ..., description="方向盘/内后视镜"
    )
    interior_charging: InteriorCharging = Field(..., description="车内充电")
    seat_configuration: SeatConfiguration = Field(..., description="座椅配置")
    audio_lighting: AudioAndLighting = Field(..., description="音响/车内灯光")
    air_conditioning: AirConditioningAndRefrigerator = Field(
        ..., description="空调/冰箱"
    )
    color: PersonalizationColor = Field(..., description="颜色")
    optional_package: OptionalPackage = Field(..., description="选装包")
