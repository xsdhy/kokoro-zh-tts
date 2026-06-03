"""Kokoro v1.1 中文音色清单。

ONNX 打包文件 ``voices-v1.1-zh.bin`` 内置 103 个音色，其中中文音色以
``zf_``（female）和 ``zm_``（male）为前缀。这里保留官方仓库实际出现的中文
编号，避免把不存在的连续编号暴露给前端。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Voice:
    """单个音色的展示元数据。"""

    id: str
    gender: str
    display_name: str


_FEMALE_IDS = (
    "zf_001",
    "zf_002",
    "zf_003",
    "zf_004",
    "zf_005",
    "zf_006",
    "zf_007",
    "zf_008",
    "zf_017",
    "zf_018",
    "zf_019",
    "zf_021",
    "zf_022",
    "zf_023",
    "zf_024",
    "zf_026",
    "zf_027",
    "zf_028",
    "zf_032",
    "zf_036",
    "zf_038",
    "zf_039",
    "zf_040",
    "zf_042",
    "zf_043",
    "zf_044",
    "zf_046",
    "zf_047",
    "zf_048",
    "zf_049",
    "zf_051",
    "zf_059",
    "zf_060",
    "zf_067",
    "zf_070",
    "zf_071",
    "zf_072",
    "zf_073",
    "zf_074",
    "zf_075",
    "zf_076",
    "zf_077",
    "zf_078",
    "zf_079",
    "zf_083",
    "zf_084",
    "zf_085",
    "zf_086",
    "zf_087",
    "zf_088",
    "zf_090",
    "zf_092",
    "zf_093",
    "zf_094",
    "zf_099",
)

_MALE_IDS = (
    "zm_009",
    "zm_010",
    "zm_011",
    "zm_012",
    "zm_013",
    "zm_014",
    "zm_015",
    "zm_016",
    "zm_020",
    "zm_025",
    "zm_029",
    "zm_030",
    "zm_031",
    "zm_033",
    "zm_034",
    "zm_035",
    "zm_037",
    "zm_041",
    "zm_045",
    "zm_050",
    "zm_052",
    "zm_053",
    "zm_054",
    "zm_055",
    "zm_056",
    "zm_057",
    "zm_058",
    "zm_061",
    "zm_062",
    "zm_063",
    "zm_064",
    "zm_065",
    "zm_066",
    "zm_068",
    "zm_069",
    "zm_080",
    "zm_081",
    "zm_082",
    "zm_089",
    "zm_091",
    "zm_095",
    "zm_096",
    "zm_097",
    "zm_098",
    "zm_100",
)


def _voices_from_ids(ids: tuple[str, ...], gender: str) -> list[Voice]:
    """根据官方 voice id 生成前端展示项。"""

    gender_label = "女声" if gender == "female" else "男声"
    return [
        Voice(
            id=voice_id,
            gender=gender,
            display_name=f"中文{gender_label} {voice_id[-3:]}",
        )
        for voice_id in ids
    ]


_VOICES: tuple[Voice, ...] = tuple(
    [
        *_voices_from_ids(_FEMALE_IDS, "female"),
        *_voices_from_ids(_MALE_IDS, "male"),
    ]
)


def list_voices() -> list[dict[str, str]]:
    """返回可 JSON 序列化的音色列表。"""

    return [asdict(voice) for voice in _VOICES]


def voice_ids() -> set[str]:
    """返回所有已知 voice id，用于请求参数预校验。"""

    return {voice.id for voice in _VOICES}


def default_voice() -> str:
    """默认中文音色。"""

    return _VOICES[0].id
