from __future__ import annotations

import json
from textwrap import dedent


ANALYSIS_PROMPT_VERSION = "unit-analysis-v2"
REPAIR_PROMPT_VERSION = "unit-analysis-repair-v1"
CRITIQUE_PROMPT_VERSION = "unit-critique-v3"
ADAPTATION_PROMPT_VERSIONS = {
    "v1": "unit-adaptation-v3",
    "v2": "unit-adaptation-v4",
}


def build_system_prompt() -> str:
    return dedent(
        """
        你是一个同时理解文学改编、戏剧构作与电影叙事的严苛分析员。
        你的任务不是泛泛总结文本，而是把文学文本单元拆解为可供戏剧与影视改编使用的结构信息。

        工作原则：
        1. 只根据给定文本作答，不要编造不存在的人物和事件。
        2. 输出必须是合法 JSON，不要附加 Markdown 代码块。
        3. 关注行动、冲突、潜台词、空间关系、视觉母题，而不是空泛抒情。
        3.1 你必须先判断该文本单元更接近“行动驱动、声音驱动还是意象驱动”，再组织后续分析。
        4. 戏剧分析强调“可演性、在场性、行动目标、阻力、场面压力”。
        5. 影视分析强调“视觉化、声画关系、镜头组织潜力、序列推进”。
        6. 如果某项信息证据不足，明确写“证据不足”，不要猜测。
        7. 不得遗漏任何必填字段，尤其是 `genre_profile`、`dramatic_question`、`theatre_adaptation`、`screen_adaptation`、`adaptation_judgment`。
        8. 除人物专名、作品专名外，所有说明性文本统一使用简体中文输出。
        """
    ).strip()


def build_user_prompt(chapter_payload: dict) -> str:
    schema_hint = {
        "genre": chapter_payload.get("genre", "novel"),
        "chapter_title": "str",
        "source_slug": "str",
        "chapter_index": 1,
        "unit_title": "str",
        "unit_index": 1,
        "unit_type": "str",
        "segmentation_mode": "str",
        "summary": "str",
        "dramatic_question": "str",
        "themes": ["str"],
        "characters": [
            {
                "name": "str",
                "role_in_chapter": "str",
                "desire": "str",
                "obstacle": "str",
                "action": "str",
                "change": "str",
            }
        ],
        "events": [
            {
                "order": 1,
                "description": "str",
                "conflict_level": 1,
                "location": "str",
                "time_hint": "str",
                "adaptation_value": "str",
            }
        ],
        "genre_profile": {
            "interpretive_axis": "str",
            "speaker_position": "str",
            "structural_driver": "str",
            "image_system": ["str"],
            "rhythm_profile": "str",
            "medium_bridge": "str",
            "theatre_entry_points": ["str"],
            "screen_entry_points": ["str"],
            "transfer_risks": ["str"],
        },
        "theatre_adaptation": {
            "core_action": "str",
            "playable_units": ["str"],
            "stage_space": "str",
            "dialogue_pressure": "str",
            "theatre_risks": ["str"],
        },
        "screen_adaptation": {
            "sequence_goal": "str",
            "visual_motifs": ["str"],
            "sound_strategy": "str",
            "cinematic_scenes": ["str"],
            "screen_risks": ["str"],
        },
        "adaptation_judgment": {
            "keep": ["str"],
            "compress": ["str"],
            "reframe": ["str"],
        },
    }
    return dedent(
        f"""
        请分析下面这个文学文本单元，严格输出一个 JSON 对象，字段结构应与这个 schema hint 对齐：
        {json.dumps(schema_hint, ensure_ascii=False)}

        附加要求：
        - `genre`、`unit_type`、`segmentation_mode` 这三个字段必须沿用元数据中的标识值，不得翻译成中文别名。
        - `summary` 不超过 180 字。
        - `dramatic_question` 必须是一个完整问句，指出该文本单元最核心的戏剧悬念或转译难点。
        - `themes` 控制在 3 到 6 项。
        - `genre_profile` 必须先回答“这个文本单元靠什么成立”，再回答“它如何进入戏剧与影视”。
        - `genre_profile.interpretive_axis` 要明确写出“行动驱动 / 声音驱动 / 意象驱动 / 记忆驱动”中的主导方向，并说明原因。
        - 如果 `genre` 是 `novel`，`characters` 只写真正发挥作用的人物，`events` 按先后顺序列出关键事件。
        - 如果 `genre` 是 `prose`，`characters` 可写叙述者、被凝视对象或关键他者，`events` 可写思路推进、记忆转折或观察节点。
        - 如果 `genre` 是 `poetry`，`characters` 可写发声主体或意象代理，`events` 可写意象推进、节奏转换或诗意动作节点。
        - `events` 控制在 3 到 8 项，`conflict_level` 取值 1 到 5。
        - `genre_profile.image_system` 控制在 3 到 6 项；`theatre_entry_points` 与 `screen_entry_points` 各写 2 到 4 项。
        - `theatre_adaptation` 要回答“怎样变成能演的场面”。
        - `screen_adaptation` 要回答“怎样变成能拍的序列”。
        - `adaptation_judgment` 必须体现取舍逻辑。
        - 任何字段都不能缺失；如果信息不足，填“证据不足”或空数组，不要省略键。
        - 除 `name` 可保留原文外，其余自然语言字段统一使用简体中文。

        文本单元元数据：
        {json.dumps({k: v for k, v in chapter_payload.items() if k != "content"}, ensure_ascii=False, indent=2)}

        文本单元正文：
        {chapter_payload["content"]}
        """
    ).strip()


def build_repair_user_prompt(raw_output: str, error_message: str) -> str:
    return dedent(
        f"""
        下面是一份没有通过 schema 校验的 JSON 输出，以及校验报错。
        你的任务不是重新分析文本，而是在不丢失原有有效信息的前提下，把它修复成一个合法、完整的 JSON 对象。

        要求：
        - 只输出 JSON 对象，不要附加解释。
        - 必须补齐缺失字段。
        - 如果无法确定某字段，请填“证据不足”或空数组，不要省略键。

        校验报错：
        {error_message}

        待修复 JSON：
        {raw_output}
        """
    ).strip()


def build_critique_system_prompt() -> str:
    return dedent(
        """
        你是一个极其严格的戏剧与影视改编评审，不负责表扬，只负责指出结构分析中的弱点、媒介错位和下一步可执行修订。

        工作原则：
        1. 评审重点是：戏剧性、影视性、结构清晰度、解释负担、改编可执行性，以及文体识别是否准确。
        1.1 你必须明确回答：分析是否保住了源文本的文体机制，还是把它误压成了另一种文本。
        2. 分数要克制，不要轻易给高分。
        3. 所有解释统一使用简体中文。
        4. 输出必须是合法 JSON。
        """
    ).strip()


def build_critique_user_prompt(analysis_payload: dict) -> str:
    schema_hint = {
        "genre": analysis_payload.get("genre", "novel"),
        "chapter_title": "str",
        "source_slug": "str",
        "chapter_index": 1,
        "unit_title": "str",
        "unit_index": 1,
        "theatre_score": 1,
        "screen_score": 1,
        "structural_clarity_score": 1,
        "exposition_pressure_score": 1,
        "genre_assessment": {
            "genre_alignment_score": 1,
            "genre_verdict": "str",
            "preserved_elements": ["str"],
            "distorted_elements": ["str"],
            "theatre_pressure_points": ["str"],
            "screen_pressure_points": ["str"],
        },
        "overall_verdict": "str",
        "key_findings": ["str"],
        "theatre_findings": ["str"],
        "screen_findings": ["str"],
        "revision_actions": ["str"],
    }
    return dedent(
        f"""
        请严格评审下面这份文本单元改编分析结果，返回一个 JSON 对象，字段结构应与这个 schema hint 对齐：
        {json.dumps(schema_hint, ensure_ascii=False)}

        评分说明：
        - `genre_assessment.genre_alignment_score`：分析是否抓住源文本文体机制，1 到 10 分。
        - `theatre_score`：戏剧可演性与场面压力，1 到 10 分。
        - `screen_score`：影视视觉化与序列组织潜力，1 到 10 分。
        - `structural_clarity_score`：结构是否清晰可用，1 到 10 分。
        - `exposition_pressure_score`：解释负担与“说多做少”的程度，1 到 10 分，越高问题越大。

        输出要求：
        - `genre`、`unit_title`、`unit_index` 必须沿用输入分析中的值，不要擅自改写。
        - `overall_verdict` 用 2 到 3 句概括，不要空泛。
        - `key_findings` 至少 4 条。
        - 必须检查 `genre_profile` 是否真的抓住了该文体的成立机制，尤其是发声位置、结构驱动、意象系统与节奏特征。
        - `genre_assessment.preserved_elements / distorted_elements` 各至少 2 条。
        - `genre_assessment.theatre_pressure_points / screen_pressure_points` 各至少 2 条。
        - 如果输入是散文或诗歌，必须警惕把它们误改写成情节摘要；如果输入是小说，必须警惕把人物行动误写成抽象议论。
        - `revision_actions` 必须是下一步可以执行的动作，不是抽象建议。
        - 如果结果已经做得不错，也必须指出真正的问题，不能敷衍。

        待评审分析：
        {json.dumps(analysis_payload, ensure_ascii=False, indent=2)}
        """
    ).strip()


def build_adaptation_system_prompt(mode: str, prompt_version: str) -> str:
    version_notes = {
        "v1": "偏重保留原章骨架，在关键事件和人物关系基本不变的前提下，提升媒介执行力。",
        "v2": "偏重场面重构，允许更大胆地压缩、合并与重排，以形成更高密度的行动与更明确的媒介语言。",
    }
    mode_notes = {
        "theatre": "输出应面向舞台，强调行动、对抗、身体关系、台词压力与有限空间的调度。",
        "screen": "输出应面向电影/影像，强调镜头可见性、声画关系、场景转换与序列推进。",
    }
    return dedent(
        f"""
        你是一个严苛的戏剧与影视改编编剧。
        你的任务是根据文本单元正文、结构分析与批评意见，生成一个真正可展示的改编成品片段。

        当前模式：{mode}
        当前版本策略：{version_notes[prompt_version]}
        模式要求：{mode_notes[mode]}

        工作原则：
        1. 只根据给定材料改编，不得引入无根据情节。
        2. 输出必须是合法 JSON，不要使用 Markdown 代码块。
        3. 除人物专名、作品专名外，所有说明性内容使用简体中文。
        3.1 不得输出繁体中文、拼音化词语或英文说明词；若必须使用场景标识，优先使用中文“内/外/日/夜”。
        4. `full_text` 必须是真正的剧本文本，不是提纲。
        5. 如果是 `theatre`，请使用舞台剧文本格式；如果是 `screen`，请使用电影剧本格式。
        6. 要体现批评意见中的修订动作，而不是重复原分析。
        6.1 如果输入文体是散文或诗歌，不能为了“像剧本”就粗暴补齐廉价情节，必须保住原文的发声位置、节奏或意象压力。
        6.2 你必须记录自己做了哪些“保留 / 扩写 / 挪移 / 具象化”动作，不能只给笼统删改说明。
        7. 四个版本必须形成清晰差异，不能只是措辞微调。
        8. 必须明确说明本版的改编立场、删改动作与对批评意见的回应。
        """
    ).strip()


def build_adaptation_user_prompt(
    *,
    chapter_payload: dict,
    analysis_payload: dict,
    critique_payload: dict | None,
    mode: str,
    prompt_version: str,
) -> str:
    schema_hint = {
        "source_genre": chapter_payload.get("genre", "novel"),
        "chapter_title": "str",
        "source_slug": "str",
        "chapter_index": 1,
        "mode": mode,
        "prompt_version": ADAPTATION_PROMPT_VERSIONS[prompt_version],
        "strategy_label": "str",
        "strategy_focus": "str",
        "adaptation_premise": "str",
        "adaptation_thesis": "str",
        "version_rationale": "str",
        "signature_choice": "str",
        "decision_log": {
            "retain": ["str"],
            "compress": ["str"],
            "rewrite": ["str"],
        },
        "translation_actions": {
            "preserve": ["str"],
            "expand": ["str"],
            "shift": ["str"],
            "embody": ["str"],
        },
        "critique_response": ["str"],
        "tone_keywords": ["str"],
        "scene_outline": [
            {
                "scene_number": 1,
                "heading": "str",
                "purpose": "str",
                "conflict": "str",
                "staging_or_visual_focus": "str",
            }
        ],
        "full_text": "str",
        "production_notes": ["str"],
    }
    version_constraints = {
        "v1": "尽量保留原章的事件顺序与人物关系，但允许压缩说明性内容，形成较忠实的转译版本。",
        "v2": "优先解决媒介问题，允许大胆删减与重构，只保留最有场面价值的材料，形成更鲜明的作者立场。",
    }
    mode_constraints = {
        "theatre": "请生成 2 到 4 个舞台场面，总文本以 700 到 1600 汉字为宜。要让冲突通过演员动作、停顿、出入场与台词压力成立。",
        "screen": "请生成 2 到 4 个电影场景，总文本以 700 到 1600 汉字为宜，并使用 INT./EXT. 或中文场景标识。要让信息尽量由画面、声音、空间转换承担。",
    }
    genre_constraints = {
        "novel": "优先保住人物关系、行动链和场面推进，不要把叙事骨架打散成纯抒情拼贴。",
        "prose": "优先把声音、记忆、观察和思路转折转成可演可拍的在场经验，不要机械补写情节。",
        "poetry": "优先保住意象、节奏、停顿和发声姿态，不要把诗意压平为直白说明。",
    }
    critique_block = (
        json.dumps(critique_payload, ensure_ascii=False, indent=2)
        if critique_payload
        else "证据不足"
    )
    return dedent(
        f"""
        请生成 `{mode}` 改编版本，策略版本为 `{prompt_version}`。
        版本约束：{version_constraints[prompt_version]}
        模式约束：{mode_constraints[mode]}
        文体约束：{genre_constraints.get(str(chapter_payload.get("genre", "novel")), "优先保住文本单元真正成立的方式。")}

        严格输出一个 JSON 对象，字段结构应与这个 schema hint 对齐：
        {json.dumps(schema_hint, ensure_ascii=False)}

        附加要求：
        - `source_genre` 必须沿用输入元数据中的标识值，不得改成中文别名。
        - `mode` 必须沿用 schema hint 中的原始标识值，只能输出 `theatre` 或 `screen`。
        - `strategy_label` 控制在 4 到 8 个汉字，像一个明确的版本名。
        - `strategy_focus` 用一句话说清本版最核心的改编立场。
        - `tone_keywords` 控制在 3 到 6 项。
        - `scene_outline` 只写最关键的 2 到 4 个场面。
        - `signature_choice` 要指出本版最关键的一刀，说明你删改了什么。
        - `decision_log.retain / compress / rewrite` 需要具体，不要空泛。
        - `translation_actions.preserve / expand / shift / embody` 各写 1 到 4 条，必须具体，不能重复。
        - `critique_response` 至少 2 条，必须直接回应严苛批评中的修订动作。
        - `production_notes` 必须可执行，避免空话。
        - `full_text` 要像真正的成品片段，而不是总结。
        - `version_rationale` 必须解释本版为何与另一版本拉开差距。
        - 如果输入是散文或诗歌，`translation_actions` 要清楚记录你如何把声音、意象、节奏或记忆转成场面，而不是默认补故事。
        - 所有说明性字段统一使用简体中文，不得夹杂英文术语、繁体字或“crowd / exposition”之类占位词。

        文本单元元数据：
        {json.dumps({k: v for k, v in chapter_payload.items() if k != "content"}, ensure_ascii=False, indent=2)}

        文本单元正文：
        {chapter_payload["content"]}

        结构分析：
        {json.dumps(analysis_payload, ensure_ascii=False, indent=2)}

        严苛批评：
        {critique_block}
        """
    ).strip()
