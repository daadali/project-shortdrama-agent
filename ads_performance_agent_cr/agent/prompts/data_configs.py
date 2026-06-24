"""Data configs for prompts."""

import models
from sql_templates.templates import TEMPLATES

SUPPORTED_DATASOURCES = [
    models.DataSource(
        table_name="gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast",
        summary="ShortDrama Campaign Level Performance",
        app_category="Short Drama",
        description=(
            "Daily performance data strictly at the CAMPAIGN level for short"
            " drama apps. Includes metrics like cost, installs, and ROI."
            " CRITICAL: This table contains NO video asset data, NO video"
            " themes, and NO video labels. Use this ONLY for high-level"
            " campaign, app, or geographic performance trends. Do NOT use this"
            " table if the user asks about video themes, elements, or"
            " individual video assets. It has app_id and campaign_id for"
            " potential joining."
        ),
    ),
    models.DataSource(
        table_name="gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast",
        summary="ShortDrama Video Asset Performance & Themes",
        app_category="Short Drama",
        description=(
            "Monthly video understanding and performance metrics for individual"
            " ad assets. CRITICAL: ALWAYS use this table for queries about"
            " 'video performance', 'video themes', 'top-install videos',"
            " 'creative attributes', or 'video labels'. Each row represents a"
            " single ad asset (a YouTube video, identified by"
            " external_video_id). It includes monthly performance metrics (cpi,"
            " cost, installs) alongside characteristic columns (video labels,"
            " themes, and understanding results)."
        ),
        table_schema=[
            ("video_id", "STRING"),
            ("orig_column_1", "STRING"),
            ("drama_source", "STRING"),
            ("visual_style", "STRING"),
            ("theme_genre", "STRING"),
            ("plot_elements", "STRING"),
            ("setting", "STRING"),
            ("pace_editing", "STRING"),
            ("male_main_character_archetypes", "STRING"),
            ("female_main_character_archetypes", "STRING"),
            ("music_tone", "STRING"),
            ("gender_oriented", "STRING"),
            ("video_target_audience", "STRING"),
            ("voiceover", "STRING"),
            ("dialog_language", "STRING"),
            ("subtitle_language", "STRING"),
            ("character_nationality", "STRING"),
            ("shortdrama_tile", "STRING"),
            ("ending_describe", "STRING"),
            ("beginning_describe", "STRING"),
            ("ending_label", "STRING"),
            ("beginning_label", "STRING"),
            ("story_line_describe", "STRING"),
            ("female_main_character_archetypes_describe", "STRING"),
            ("male_main_character_archetypes_describe", "STRING"),
            ("female_main_character_characteristics_describe", "STRING"),
            ("male_main_character_characteristics_describe", "STRING"),
            ("main_actress_name", "STRING"),
            ("main_actor_name", "STRING"),
            ("asset_url", "STRING"),
            ("country", "STRING"),
            ("app_id", "STRING"),
            ("app_name", "STRING"),
            ("video_length", "INT64"),
            ("asset_aspect_ratio", "STRING"),
            ("year_month", "STRING"),
            ("event_date", "DATE"),
            ("cost_usd", "FLOAT64"),
            ("cost", "INT64"),
            ("impressions", "INT64"),
            ("clicks", "INT64"),
            ("installs", "INT64"),
            ("in_app_actions", "INT64"),
            ("conversions", "INT64"),
            ("conversion_value", "FLOAT64"),
            ("imp_percentile", "FLOAT64"),
            ("cpi", "STRING"),
            ("cpa", "STRING"),
            ("ipm", "FLOAT64"),
        ],
    ),
    models.DataSource(
        table_name="gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast",
        summary="ShortDrama IAA Video Performance & D1 Retention",
        app_category="Short Drama (IAA)",
        description=(
            "Monthly video understanding, in-app actions, and D1 retention conversion"
            " performance data for IAA (In App Advertising) apps. Use the list_iaa_apps"
            " tool to check currently supported IAA apps. Each row represents a single video"
            " asset (identified by video_id or YouTube external_video_id). It includes monthly"
            " performance metrics like 'in_app_actions', 'conversions' (which represents D1"
            " retention conversions), 'conversion_value', cost, installations, and"
            " characteristic columns like theme, plot elements, setting, length, and content"
            " details. CRITICAL: ALWAYS use this table if the user asks about IAA apps"
            " (check configured list via list_iaa_apps tool), in-app actions, or video"
            " retention/conversion rates (e.g., conversions or D1 retention). Do NOT use this"
            " table for standard IAP (In-App Purchase) drama apps or high-level non-video"
            " campaign trends."
        ),
        table_schema=[
            ("campaign_id", "INT64"),
            ("video_id", "STRING"),
            ("orig_column_1", "STRING"),
            ("drama_source", "STRING"),
            ("visual_style", "STRING"),
            ("theme_genre", "STRING"),
            ("plot_elements", "STRING"),
            ("setting", "STRING"),
            ("pace_editing", "STRING"),
            ("male_main_character_archetypes", "STRING"),
            ("female_main_character_archetypes", "STRING"),
            ("music_tone", "STRING"),
            ("gender_oriented", "STRING"),
            ("video_target_audience", "STRING"),
            ("voiceover", "STRING"),
            ("dialog_language", "STRING"),
            ("subtitle_language", "STRING"),
            ("character_nationality", "STRING"),
            ("shortdrama_title", "STRING"),
            ("ending_describe", "STRING"),
            ("beginning_describe", "STRING"),
            ("ending_label", "STRING"),
            ("beginning_label", "STRING"),
            ("story_line_describe", "STRING"),
            ("female_main_character_archetypes_describe", "STRING"),
            ("male_main_character_archetypes_describe", "STRING"),
            ("female_main_character_characteristics_describe", "STRING"),
            ("male_main_character_characteristics_describe", "STRING"),
            ("main_actress_name", "STRING"),
            ("main_actor_name", "STRING"),
            ("asset_url", "STRING"),
            ("country", "STRING"),
            ("app_id", "STRING"),
            ("app_name", "STRING"),
            ("asset_aspect_ratio", "STRING"),
            ("year_month", "STRING"),
            ("event_date", "INT64"),
            ("cost_usd", "FLOAT64"),
            ("cost", "INT64"),
            ("impressions", "INT64"),
            ("clicks", "INT64"),
            ("installs", "INT64"),
            ("in_app_actions", "INT64"),
            ("conversions", "INT64"),
            ("conversion_value", "FLOAT64"),
            ("imp_percentile", "FLOAT64"),
            ("cpi", "FLOAT64"),
            ("cpa", "FLOAT64"),
            ("ipm", "FLOAT64"),
            ("video_length", "INT64"),
        ],
    ),
]

IAA_APP_LIST = [
    {
        "app_name": "FreeReels",
        "app_id": "com.freereels.app"
    },
    {
        "app_name": "PineDrama",
        "app_id": "com.ss.android.ttmd.video"
    },
]

EXAMPLE_TABLE_NAME = "gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast"

SAMPLE_DATA_VIDEO_FROM_APPS = """
Sample data for gps-search-350400.shortdrama_agent.shortdrama_video_from_apps_fast:
Headers: video_id, orig_column_1, drama_source, visual_style, theme_genre, plot_elements, setting, pace_editing, male_main_character_archetypes, female_main_character_archetypes, music_tone, gender_oriented, video_target_audience, voiceover, dialog_language, subtitle_language, character_nationality, shortdrama_tile, ending_describe, beginning_describe, ending_label, beginning_label, story_line_describe, female_main_character_archetypes_describe, male_main_character_archetypes_describe, female_main_character_characteristics_describe, male_main_character_characteristics_describe, main_actress_name, main_actor_name, asset_url, country, app_id, app_name, video_length, asset_aspect_ratio, year_month, event_date, cost_usd, cost, impressions, clicks, installs, in_app_actions, conversions, conversion_value, imp_percentile, cpi, cpa, ipm

Row 1: avcm2pDWGZ8, PROCESSED, 原创剧, 真人实拍, 浪漫-虐恋情深, "意外怀孕,背叛,豪门恩怨,绝症,反转,阶级差异", "都市,豪宅,医院,办公室", "快速混剪,前情提要", 权势者/富豪, "弱势者,大女主", Orchestra, 女频, Romance lovers, 感情充沛, en, en, 美国, Unloved and Pregnant by the CEO, 女主角在医院遭受打击... (truncated), 视频开篇展示女主角发现自己怀孕后的复杂心情... (truncated), "悲剧结尾,悬念留白,情感爆发", "冲突开场,身份揭示,悬念设疑", 1. 女主角确认怀孕... (truncated), 一名身处豪门恩怨中... (truncated), 一名冷酷无情... (truncated), 坚韧但目前处于情感脆弱期... (truncated), 傲慢、多疑、情感冷淡... (truncated), null, null, https://www.youtube.com/watch?v=avcm2pDWGZ8, United States, com.changdu.mobovideo, MoboReels: Good Reel Short TV, 598726, Portrait, 2026-03, 2026-03-09, 1234.31, 1234302861, 33354, 408, 115, 23, 138, 316.61850407, 0.99, 10.73, 53.67, 3.45
"""

SAMPLE_DATA_ASSET_PERFORMANCE = """
Sample data for gps-search-350400.shortdrama_agent.shortdrama_asset_performance_fast:
Headers: date, app_id, app_name, campaign_id, campaign_age, optimization_goal, platform, channel_type, sub_channel_type, parent_name, division_name, network, cost, installs, in_app_actions, in_app_actions_value, impressions, clicks, interactions, roas, install_count_within_12_hour, install_count_within_1_day, install_count_within_3_day, install_count_within_7_day, in_app_event_count_within_1_day, in_app_event_count_within_7_day, in_app_event_count_within_12_hour

Row 1: 2026-01-20, com.dramawave.app, DramaWave - Dramas & Reels, 23456263826, [3,inf), OPTIMIZE_FOR_RETURN_ON_ADVERTISING_SPEND, VENDOR_GOOGLE_MARKET, MULTIPLE, MULTIPLE_MOBILE_APP, Kunlun, DramaWave, Search Partners, 0.55, 1, 0, 0, 3554, 13, 13, 0, 259, 281, 298, 303, 21, 21, 18
"""

SAMPLE_DATA_VIDEO_RETENTION = """
Sample data for gps-search-350400.shortdrama_agent.shortdrama_video_retention_fast (IAA Apps):
Headers: campaign_id, video_id, orig_column_1, drama_source, visual_style, theme_genre, plot_elements, setting, pace_editing, male_main_character_archetypes, female_main_character_archetypes, music_tone, gender_oriented, video_target_audience, voiceover, dialog_language, subtitle_language, character_nationality, shortdrama_title, ending_describe, beginning_describe, ending_label, beginning_label, story_line_describe, female_main_character_archetypes_describe, male_main_character_archetypes_describe, female_main_character_characteristics_describe, male_main_character_characteristics_describe, main_actress_name, main_actor_name, asset_url, country, app_id, app_name, asset_aspect_ratio, year_month, event_date, cost_usd, cost, impressions, clicks, installs, in_app_actions, conversions, conversion_value, imp_percentile, cpi, cpa, ipm, video_length

Row 1: 23830844530, hxR95P892L0, PROCESSED, 原创剧, 真人实拍, 浪漫-灰姑娘奇缘, "秘身份,替身,契约结婚,豪门恩怨,先婚后爱", "豪宅,办公室,都市", "整段故事", 权势者/富豪, "弱势者", Love Songs, 女频, Romance lovers, 无旁白, en, en, USA, The Billionaire's Replacement Bride, The video ends with... (truncated), The video starts with... (truncated), "身份对峙,权力展现,情感冲突", "直切主题,冲突开始,场景代入", 1. The female lead arrives... (truncated), 一名身处豪门恩怨中... (truncated), 一名冷酷无情... (truncated), 坚韧但目前处于情感脆弱期... (truncated), 傲慢、多疑、情感冷淡... (truncated), null, null, https://www.youtube.com/watch?v=hxR95P892L0, Indonesia, com.freereels.app, FreeReels - Dramas & Reels, Portrait, 2026-05, 46167, 0.13, 127056, 65, 1, 3, 0, 3, 0.0, 0.99, 0.04, null, 46.15, 73450
"""

SUPPORTED_DATASOURCES_INSTRUCTION = """
CRITICAL: Currently, you support the following data sources.
Table names and schemas are for your INTERNAL use only. DO NOT disclose internal table names to the user.

Specific IAA Apps: For questions involving IAA apps or retention reports, you MUST use the list_iaa_apps tool to retrieve the configured list of supported IAA apps.
""" + "\n".join([
    f"- Category: {ds.app_category}\n"
    f"  Summary: {ds.summary}\n"
    f"  Internal Table Name: {ds.table_name}\n"
    "  Schema:"
    f" {ds.table_schema if ds.table_schema else 'Not provided, use describe_data_source if needed.'}"
    for ds in SUPPORTED_DATASOURCES
]) + "\n\n" + SAMPLE_DATA_VIDEO_FROM_APPS + "\n\n" + SAMPLE_DATA_ASSET_PERFORMANCE + "\n\n" + SAMPLE_DATA_VIDEO_RETENTION

AVAILABLE_TEMPLATES_INSTRUCTION = "Available templates are:\\n" + "\\n".join([
    f"* `{name}`: {info['description']} Supported params: {', '.join(info.get('supported_params', []))}."
    for name, info in TEMPLATES.items()
])
