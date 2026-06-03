from datetime import datetime
import os
from pprint import pprint
from typing import Any, Dict, List, Optional

import aiohttp
from rich import print

from core.config import Settings
from schema.scheam_autohmoe_detail_search import (
    ActiveSafety,
    AirConditioningAndRefrigerator,
    AudioAndLighting,
    BasicParameters,
    CarBody,
    CarConfiguration,
    ChassisAndSteering,
    DrivingControl,
    DrivingFunction,
    DrivingHardware,
    Engine,
    ExteriorAndSecurity,
    ExteriorLighting,
    ExteriorMirror,
    InteriorCharging,
    OptionalPackage,
    PassiveSafety,
    PersonalizationColor,
    ScreenAndSystem,
    SeatConfiguration,
    SmartConfiguration,
    SteeringWheelAndMirror,
    SunroofAndGlass,
    Transmission,
    WheelsAndBrakes,
)
from schema.schema_autohome_search import CarSeriesInfo
from functools import wraps


def log_fun(func):
    def wrapper(*args, **kwargs):
        result = func(*args,**kwargs)
        os.makedirs("./log",exist_ok=True)
        with open(f"./log/{func.__name__}.txt", "a") as f:
            f.write(str(result))
        return result
    return wrapper

def print_rich(data: Any, index="1"):
    pprint(str(index) + "-" * 40)
    pprint(data)
    pprint(str(index) + "-" * 40)


def draw_graph_image(graph: any):
    graph_image = graph.get_graph(xray=True).draw_mermaid_png()
    date_str = datetime.now().strftime("%Y%m%d%H%M%S")
    with open(f"{Settings.LANGGRAPH_DRAW_PATH}/graph_{date_str}.png", "wb") as f:
        f.write(graph_image)


# 读取prompt
def read_prompt(prompt_name: str) -> str:
    try:
        with open(f"{Settings.PROMPT_PATH}/{prompt_name}.txt") as file:
            return file.read()
    except:
        return False


# 通用异步请求函数
async def make_http_request(
    url: str,
    method: str = "GET",
    headers: Optional[dict[str, str]] = None,
    playload: Optional[str] = None,
    timeout: int = 10,
) -> dict[str, Any]:
    """通用的异步HTTP请求函数

    Args:
        url (str): 完整的请求URL
        method (str): HTTP方法，默认为GET
        headers (Optional[Dict[str, str]]): 请求头字典
        payload (Optional[str]): 请求体数据
        timeout (int): 请求超时时间（秒）

    Returns:
        Dict[str, Any]: 包含响应状态、数据和头信息的字典
    """
    if headers is None:
        headers = {}

    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=timeout)
        ) as session:
            async with session.request(
                method=method,
                url=url,
                headers=headers,
                data=playload,
            ) as response:
                response_text = await response.text()
                return {
                    "status_code": response.status,
                    "data": response_text,
                    "headers": dict(response.headers),
                    "url": str(response.url),
                    "success": response.status < 400,
                }
    except aiohttp.ClientError as e:
        return {
            "status_code": None,
            "data": None,
            "headers": {},
            "url": url,
            "success": False,
            "error": str(e),
        }
    except aiohttp.ClientTimeout:
        return {
            "status_code": None,
            "data": None,
            "headers": {},
            "url": url,
            "success": False,
            "error": "请求超时",
        }


def extract_car_series_list(raw_data: Dict[str, Any]) -> List[CarSeriesInfo]:
    """从原始数据中提取CarSeriesInfo列表

    Args:
        raw_data (Dict[str, Any]): 从汽车之家API获取的原始数据

    Returns:
        List[CarSeriesInfo]: CarSeriesInfo对象列表
    """
    try:
        page_props = raw_data.get("pageProps", {})

        # 提取车系列表
        series_list = page_props.get("seriesList", {})
        series_groups = series_list.get("seriesgrouplist", [])

        # 处理车系数据，转换为CarSeriesInfo对象
        car_series_list = []
        for series in series_groups:
            try:
                car_series = CarSeriesInfo(
                    seriesid=series.get("seriesid", 0),
                    seriesname=series.get("seriesname", ""),
                    seriesimg=series.get("seriesimg", ""),
                    seriesminprice=series.get("seriesminprice", 0),
                    seriesmaxprice=series.get("seriesmaxprice", 0),
                    average=series.get("average", 0.0),
                    specnum=series.get("specnum", 0),
                    fctname=series.get("fctname", ""),
                    levelname=series.get("levelname", ""),
                    structure=series.get("structure", ""),
                    displacement=series.get("displacement", ""),
                    transmission=series.get("transmission", ""),
                    newenergy=series.get("newenergy", 0),
                )
                car_series_list.append(car_series)
            except Exception as e:
                # 如果某个车系数据有问题，记录错误但继续处理其他车系
                print(f"跳过无效车系数据: {e}")
                continue

        return car_series_list

    except Exception as e:
        print(f"数据提取失败: {str(e)}")
        return []


def extract_car_config_list(raw_data: Dict[str, Any]) -> List[CarConfiguration]:
    """从原始数据中提取CarConfiguration列表

    Args:
        raw_data (Dict[str, Any]): 从汽车之家API获取的原始数据

    Returns:
        List[CarConfiguration]: CarConfiguration对象列表
    """
    try:
        result = raw_data.get("result", {})
        data_list = result.get("datalist", [])

        car_config_list = []
        for data in data_list:
            try:
                # 提取参数配置信息
                param_conf_list = data.get("paramconflist", [])

                # 创建一个字典来存储所有参数
                params_dict = {}
                for param in param_conf_list:
                    title_id = param.get("titleid")
                    item_name = param.get("itemname")
                    sublist = param.get("sublist", [])

                    # 如果有子列表，合并所有值
                    if sublist:
                        value = " / ".join(
                            [
                                sub.get("value", "")
                                for sub in sublist
                                if sub.get("value")
                            ]
                        )
                    else:
                        value = item_name

                    params_dict[title_id] = value

                # 根据title_id创建各个配置对象
                basic_params = BasicParameters(
                    model_name=params_dict.get(1, ""),
                    manufacturer_price=params_dict.get(3, ""),
                    dealer_price=params_dict.get(2, ""),
                    manufacturer=params_dict.get(4, ""),
                    level=params_dict.get(5, ""),
                    energy_type=params_dict.get(6, ""),
                    emission_standard=params_dict.get(7, ""),
                    launch_time=params_dict.get(8, ""),
                    max_power=params_dict.get(9, ""),
                    max_torque=params_dict.get(10, ""),
                    transmission=params_dict.get(11, ""),
                    body_structure=params_dict.get(12, ""),
                    engine=params_dict.get(13, ""),
                    dimensions=params_dict.get(14, ""),
                    acceleration_0_100=params_dict.get(15, ""),
                    max_speed=params_dict.get(16, ""),
                    fuel_consumption=params_dict.get(17, ""),
                    warranty=params_dict.get(18, ""),
                    curb_weight=params_dict.get(19, ""),
                    max_laden_weight=params_dict.get(20, ""),
                )

                car_body = CarBody(
                    length=params_dict.get(21, ""),
                    width=params_dict.get(22, ""),
                    height=params_dict.get(23, ""),
                    wheelbase=params_dict.get(24, ""),
                    front_track=params_dict.get(25, ""),
                    rear_track=params_dict.get(26, ""),
                    approach_angle=params_dict.get(27, ""),
                    departure_angle=params_dict.get(28, ""),
                    body_structure=params_dict.get(29, ""),
                    door_opening_method=params_dict.get(30, ""),
                    door_count=params_dict.get(31, ""),
                    seat_count=params_dict.get(32, ""),
                    fuel_tank_capacity=params_dict.get(33, ""),
                    trunk_capacity=params_dict.get(34, ""),
                    drag_coefficient=params_dict.get(35, ""),
                )

                engine = Engine(
                    engine_model=params_dict.get(36, ""),
                    displacement_ml=params_dict.get(37, ""),
                    displacement_l=params_dict.get(38, ""),
                    intake_form=params_dict.get(39, ""),
                    engine_layout=params_dict.get(40, ""),
                    cylinder_arrangement=params_dict.get(41, ""),
                    cylinder_count=params_dict.get(42, ""),
                    valves_per_cylinder=params_dict.get(43, ""),
                    valve_mechanism=params_dict.get(44, ""),
                    max_horsepower=params_dict.get(45, ""),
                    max_power=params_dict.get(46, ""),
                    max_power_rpm=params_dict.get(47, ""),
                    max_torque=params_dict.get(48, ""),
                    max_torque_rpm=params_dict.get(49, ""),
                    max_net_power=params_dict.get(50, ""),
                    energy_type=params_dict.get(51, ""),
                    fuel_grade=params_dict.get(52, ""),
                    fuel_supply_method=params_dict.get(53, ""),
                    cylinder_head_material=params_dict.get(54, ""),
                    cylinder_block_material=params_dict.get(55, ""),
                    emission_standard=params_dict.get(56, ""),
                )

                transmission = Transmission(
                    abbreviation=params_dict.get(57, ""),
                    gear_count=params_dict.get(58, ""),
                    transmission_type=params_dict.get(59, ""),
                )

                chassis_steering = ChassisAndSteering(
                    drive_type=params_dict.get(60, ""),
                    front_suspension=params_dict.get(61, ""),
                    rear_suspension=params_dict.get(62, ""),
                    steering_assist_type=params_dict.get(63, ""),
                    body_structure=params_dict.get(64, ""),
                )

                wheels_brakes = WheelsAndBrakes(
                    front_brake_type=params_dict.get(65, ""),
                    rear_brake_type=params_dict.get(66, ""),
                    parking_brake_type=params_dict.get(67, ""),
                    front_tire_spec=params_dict.get(68, ""),
                    rear_tire_spec=params_dict.get(69, ""),
                    spare_tire_spec=params_dict.get(70, ""),
                )

                passive_safety = PassiveSafety(
                    driver_passenger_airbags=params_dict.get(71, ""),
                    side_airbags=params_dict.get(72, ""),
                    head_airbags=params_dict.get(73, ""),
                )

                active_safety = ActiveSafety(
                    abs=params_dict.get(74, ""),
                    brake_force_distribution=params_dict.get(75, ""),
                    brake_assist=params_dict.get(76, ""),
                    traction_control=params_dict.get(77, ""),
                    stability_control=params_dict.get(78, ""),
                    tire_pressure_monitoring=params_dict.get(79, ""),
                    seatbelt_reminder=params_dict.get(80, ""),
                    isofix_interface=params_dict.get(81, ""),
                    lane_departure_warning=params_dict.get(82, ""),
                    active_braking_system=params_dict.get(83, ""),
                    fatigue_driving_reminder=params_dict.get(84, ""),
                    forward_collision_warning=params_dict.get(85, ""),
                    roadside_assistance=params_dict.get(86, ""),
                )

                driving_control = DrivingControl(
                    driving_mode_switch=params_dict.get(87, ""),
                    engine_start_stop=params_dict.get(88, ""),
                    auto_hold=params_dict.get(89, ""),
                    hill_start_assist=params_dict.get(90, ""),
                )

                driving_hardware = DrivingHardware(
                    parking_radar=params_dict.get(91, ""),
                    driving_assist_camera=params_dict.get(92, ""),
                )

                driving_function = DrivingFunction(
                    cruise_control=params_dict.get(93, ""),
                    assist_driving_system=params_dict.get(94, ""),
                    assist_driving_level=params_dict.get(95, ""),
                    rear_cross_traffic_alert=params_dict.get(96, ""),
                    satellite_navigation=params_dict.get(97, ""),
                    navigation_traffic_info=params_dict.get(98, ""),
                    map_brand=params_dict.get(99, ""),
                    blind_spot_assist=params_dict.get(100, ""),
                    lane_keeping_assist=params_dict.get(101, ""),
                )

                exterior_security = ExteriorAndSecurity(
                    exterior_package=params_dict.get(102, ""),
                    wheel_material=params_dict.get(103, ""),
                    electric_tailgate=params_dict.get(104, ""),
                    inductive_tailgate=params_dict.get(105, ""),
                    engine_anti_theft=params_dict.get(106, ""),
                    central_locking=params_dict.get(107, ""),
                    key_type=params_dict.get(108, ""),
                    keyless_start=params_dict.get(109, ""),
                    keyless_entry=params_dict.get(110, ""),
                    remote_start=params_dict.get(111, ""),
                )

                exterior_lighting = ExteriorLighting(
                    low_beam_source=params_dict.get(112, ""),
                    high_beam_source=params_dict.get(113, ""),
                    led_drl=params_dict.get(114, ""),
                    adaptive_headlights=params_dict.get(115, ""),
                    auto_headlights=params_dict.get(116, ""),
                    front_fog_lights=params_dict.get(117, ""),
                    headlight_height_adjustment=params_dict.get(118, ""),
                    headlight_delay_off=params_dict.get(119, ""),
                )

                sunroof_glass = SunroofAndGlass(
                    sunroof_type=params_dict.get(120, ""),
                    electric_windows=params_dict.get(121, ""),
                    one_touch_window=params_dict.get(122, ""),
                    anti_pinch_window=params_dict.get(123, ""),
                    vanity_mirror=params_dict.get(124, ""),
                    rear_wiper=params_dict.get(125, ""),
                    rain_sensing_wipers=params_dict.get(126, ""),
                )

                exterior_mirror = ExteriorMirror(
                    exterior_mirror_function=params_dict.get(127, "")
                )

                screen_system = ScreenAndSystem(
                    central_color_screen=params_dict.get(128, ""),
                    central_screen_size=params_dict.get(129, ""),
                    bluetooth_phone=params_dict.get(130, ""),
                    phone_connectivity=params_dict.get(131, ""),
                    voice_recognition=params_dict.get(132, ""),
                    voice_zone_recognition=params_dict.get(133, ""),
                    intelligent_system=params_dict.get(134, ""),
                )

                smart_configuration = SmartConfiguration(
                    car_networking=params_dict.get(135, ""),
                    network_4g_5g=params_dict.get(136, ""),
                    ota_upgrade=params_dict.get(137, ""),
                    mobile_app_remote=params_dict.get(138, ""),
                )

                steering_wheel_mirror = SteeringWheelAndMirror(
                    steering_wheel_material=params_dict.get(139, ""),
                    steering_wheel_adjustment=params_dict.get(140, ""),
                    gear_shift_form=params_dict.get(141, ""),
                    multifunction_steering_wheel=params_dict.get(142, ""),
                    steering_wheel_paddles=params_dict.get(143, ""),
                    steering_wheel_heating=params_dict.get(144, ""),
                    steering_wheel_memory=params_dict.get(145, ""),
                    trip_computer_display=params_dict.get(146, ""),
                    digital_instrument_cluster=params_dict.get(147, ""),
                    instrument_cluster_size=params_dict.get(148, ""),
                    interior_mirror_function=params_dict.get(149, ""),
                    etc_device=params_dict.get(150, ""),
                )

                interior_charging = InteriorCharging(
                    multimedia_charging_port=params_dict.get(151, ""),
                    usb_port_count=params_dict.get(152, ""),
                    wireless_charging=params_dict.get(153, ""),
                )

                seat_configuration = SeatConfiguration(
                    seat_material=params_dict.get(154, ""),
                    sport_seats=params_dict.get(155, ""),
                    driver_seat_adjustment=params_dict.get(156, ""),
                    passenger_seat_adjustment=params_dict.get(157, ""),
                    electric_seat_adjustment=params_dict.get(158, ""),
                    front_seat_function=params_dict.get(159, ""),
                    electric_seat_memory=params_dict.get(160, ""),
                    rear_seat_adjustment_button=params_dict.get(161, ""),
                    second_row_seat_adjustment=params_dict.get(162, ""),
                    rear_seat_folding=params_dict.get(163, ""),
                    center_armrest=params_dict.get(164, ""),
                    rear_cup_holder=params_dict.get(165, ""),
                )

                audio_lighting = AudioAndLighting(
                    speaker_brand=params_dict.get(166, ""),
                    speaker_count=params_dict.get(167, ""),
                    ambient_lighting=params_dict.get(168, ""),
                )

                air_conditioning = AirConditioningAndRefrigerator(
                    ac_temperature_control=params_dict.get(169, ""),
                    rear_independent_ac=params_dict.get(170, ""),
                    rear_air_outlet=params_dict.get(171, ""),
                    temperature_zone_control=params_dict.get(172, ""),
                    air_purifier=params_dict.get(173, ""),
                    pm25_filter=params_dict.get(174, ""),
                )

                color = PersonalizationColor(
                    exterior_color=params_dict.get(175, ""),
                    interior_color=params_dict.get(176, ""),
                )

                optional_package = OptionalPackage(spoiler=params_dict.get(177, ""))

                # 创建CarConfiguration对象
                car_config = CarConfiguration(
                    basic_parameters=basic_params,
                    car_body=car_body,
                    engine=engine,
                    transmission=transmission,
                    chassis_steering=chassis_steering,
                    wheels_brakes=wheels_brakes,
                    passive_safety=passive_safety,
                    active_safety=active_safety,
                    driving_control=driving_control,
                    driving_hardware=driving_hardware,
                    driving_function=driving_function,
                    exterior_security=exterior_security,
                    exterior_lighting=exterior_lighting,
                    sunroof_glass=sunroof_glass,
                    exterior_mirror=exterior_mirror,
                    screen_system=screen_system,
                    smart_configuration=smart_configuration,
                    steering_wheel_mirror=steering_wheel_mirror,
                    interior_charging=interior_charging,
                    seat_configuration=seat_configuration,
                    audio_lighting=audio_lighting,
                    air_conditioning=air_conditioning,
                    color=color,
                    optional_package=optional_package,
                )

                car_config_list.append(car_config)
            except Exception as e:
                # 如果某个车型配置数据有问题，记录错误但继续处理其他车型
                print(f"跳过无效车型配置数据: {e}")
                continue

        return car_config_list

    except Exception as e:
        print(f"详细配置数据提取失败: {str(e)}")
        return []
