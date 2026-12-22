"""Seed realistic handloom market insights, 12-month historical demand series, and starter marketplace catalog."""

from datetime import datetime, timezone

from auth import hash_password
from db import db_session
import generative_design
from generative_design import _render_procedural_textile_png

MONTH_LABELS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

MARKET_OPPORTUNITIES = [
    {
        "insight_id": "ins_pochampally_ikat_silk",
        "name": "Pochampally Ikat Silk Saree",
        "name_te": "పోచంపల్లి ఇక్కత్ పట్టు చీర",
        "category": "Saree",
        "material": "Pure Silk",
        "recommended_colours": "Crimson, Peacock Teal, Gold",
        "motif": "Geometric Diamond Ikat",
        "required_loom": "Pit Loom",
        "required_skill": "Ikat Tie & Dye",
        "est_unit_cost": 4800.0,
        "avg_market_price": 8500.0,
        "min_market_price": 7200.0,
        "max_market_price": 10500.0,
        "region": "Hyderabad, Telangana",
        "season": "Wedding & Bathukamma",
        "description": "Strong bridal & festive demand for geometric double-ikat silk sarees in Telangana & Bengaluru.",
        "description_te": "తెలంగాణ మరియు బెంగళూరులో పెళ్లిళ్లు & బతుకమ్మ పండుగలకు పోచంపల్లి ఇక్కత్ పట్టు చీరలకు భారీ డిమాండ్ ఉంది.",
        "history": [220, 210, 235, 250, 275, 240, 230, 285, 340, 410, 445, 430],
    },
    {
        "insight_id": "ins_gadwal_cotton_silk",
        "name": "Gadwal Zari Cotton-Silk Saree",
        "name_te": "గద్వాల జరీ కాటన్-పట్టు చీర",
        "category": "Saree",
        "material": "Cotton-Silk Blend",
        "recommended_colours": "Turmeric Gold, Maroon, Emerald",
        "motif": "Temple Zari Border",
        "required_loom": "Pit Loom",
        "required_skill": "Zari Border Weaving",
        "est_unit_cost": 2600.0,
        "avg_market_price": 4800.0,
        "min_market_price": 3900.0,
        "max_market_price": 6200.0,
        "region": "Hyderabad & Vijayawada",
        "season": "Ugadi & Sankranti",
        "description": "Rising demand for lightweight cotton body with rich zari pallu for festivals and temple occasions.",
        "description_te": "ఉగాది, సంక్రాంతి పండుగలకు తేలికపాటి కాటన్ బాడీతో జరీ పల్లు గల గద్వాల చీరలకు మంచి డిమాండ్ ఉంది.",
        "history": [310, 280, 355, 330, 300, 270, 290, 325, 360, 405, 420, 460],
    },
    {
        "insight_id": "ins_mangalagiri_kurta_fabric",
        "name": "Mangalagiri Cotton Kurta Fabric",
        "name_te": "మంగళగిరి కాటన్ కుర్తా వస్త్రం",
        "category": "Fabric",
        "material": "Mercerized Cotton",
        "recommended_colours": "Indigo, Ivory, Olive, Mustard",
        "motif": "Nizam Border Stripes",
        "required_loom": "Frame Loom",
        "required_skill": "Plain & Border Weaving",
        "est_unit_cost": 650.0,
        "avg_market_price": 1350.0,
        "min_market_price": 1100.0,
        "max_market_price": 1750.0,
        "region": "Hyderabad, Bengaluru, Chennai",
        "season": "Summer & All-Season Office Wear",
        "description": "Consistent year-round demand from tailors and boutiques for breathable Nizam-border cotton fabric.",
        "description_te": "టైలర్లు మరియు బొటిక్‌ల నుండి సంవత్సరం పొడవునా నిజాం బార్డర్ కాటన్ కుర్తా వస్త్రానికి స్థిరమైన డిమాండ్ ఉంది.",
        "history": [340, 370, 430, 480, 510, 495, 460, 450, 470, 485, 465, 490],
    },
    {
        "insight_id": "ins_siddipet_gollabhama",
        "name": "Siddipet Gollabhama Cotton Saree",
        "name_te": "సిద్దిపేట గొల్లభామ కాటన్ చీర",
        "category": "Saree",
        "material": "Organic Cotton",
        "recommended_colours": "Peacock Teal, Crimson, Mustard",
        "motif": "Gollabhama Figurative Butti",
        "required_loom": "Pit Loom",
        "required_skill": "Extra-Weft Motif Weaving",
        "est_unit_cost": 1450.0,
        "avg_market_price": 2850.0,
        "min_market_price": 2400.0,
        "max_market_price": 3400.0,
        "region": "Karimnagar, Warangal, Hyderabad",
        "season": "Summer & Cultural Festivals",
        "description": "High cultural appeal for GI-tagged Siddipet motifs among sustainable fashion buyers.",
        "description_te": "GI గుర్తింపు పొందిన సిద్దిపేట గొల్లభామ డిజైన్ చీరలకు కరీంనగర్, వరంగల్ మరియు హైదరాబాద్‌లో మంచి ఆదరణ ఉంది.",
        "history": [160, 175, 205, 230, 245, 225, 210, 235, 265, 290, 280, 295],
    },
    {
        "insight_id": "ins_narayanpet_festive",
        "name": "Narayanpet Handloom Saree",
        "name_te": "నారాయణపేట చేనేత చీర",
        "category": "Saree",
        "material": "Mercerized Cotton",
        "recommended_colours": "Maroon, Emerald, Mustard, Indigo",
        "motif": "Checked Body & Temple Border",
        "required_loom": "Pit Loom",
        "required_skill": "Checkered Weaving",
        "est_unit_cost": 1100.0,
        "avg_market_price": 2150.0,
        "min_market_price": 1750.0,
        "max_market_price": 2650.0,
        "region": "Telangana & Maharashtra",
        "season": "Bathukamma & Dussehra",
        "description": "Fast-moving affordable festive handloom saree with vibrant contrast borders.",
        "description_te": "బతుకమ్మ, దసరా పండుగలకు సరసమైన ధరలో లభించే నారాయణపేట కాంట్రాస్ట్ బార్డర్ చీరలు వేగంగా అమ్ముడవుతాయి.",
        "history": [260, 255, 280, 290, 275, 265, 285, 330, 395, 450, 410, 385],
    },
    {
        "insight_id": "ins_banarasi_dupatta",
        "name": "Zari Brocade Handloom Dupatta",
        "name_te": "జరీ బ్రొకేడ్ చేనేత దుపట్టా",
        "category": "Dupatta",
        "material": "Mulberry Silk",
        "recommended_colours": "Crimson, Royal Blue, Gold",
        "motif": "Floral Jaal Brocade",
        "required_loom": "Jacquard Loom",
        "required_skill": "Jacquard Brocade",
        "est_unit_cost": 2200.0,
        "avg_market_price": 4300.0,
        "min_market_price": 3600.0,
        "max_market_price": 5500.0,
        "region": "Delhi, Hyderabad, Mumbai",
        "season": "Wedding & Festive",
        "description": "High-margin festive accessory paired with plain handloom kurtas and lehengas.",
        "description_te": "పెళ్లిళ్ల సీజన్‌లో కుర్తాలు మరియు లెహంగాలతో జతచేసే జరీ బ్రొకేడ్ దుపట్టాలకు అధిక లాభం ఉంటుంది.",
        "history": [140, 150, 165, 175, 190, 160, 170, 200, 240, 295, 330, 315],
    },
    {
        "insight_id": "ins_tussar_stole",
        "name": "Tussar Silk Handwoven Stole",
        "name_te": "టస్సర్ సిల్క్ చేనేత స్టోల్",
        "category": "Stole",
        "material": "Tussar Silk",
        "recommended_colours": "Ivory, Terracotta, Indigo",
        "motif": "Minimalist Woven Stripes",
        "required_loom": "Frame Loom",
        "required_skill": "Fine Silk Weaving",
        "est_unit_cost": 950.0,
        "avg_market_price": 1950.0,
        "min_market_price": 1600.0,
        "max_market_price": 2500.0,
        "region": "Bengaluru, Delhi, Export",
        "season": "Autumn-Winter & Corporate Gifting",
        "description": "Growing urban & gifting demand for natural undyed and indigo-accented tussar stoles.",
        "description_te": "నగర కొనుగోలుదారులు మరియు కార్పొరేట్ బహుమతుల కోసం సహజ టస్సర్ సిల్క్ స్టోల్స్‌కు డిమాండ్ పెరుగుతోంది.",
        "history": [180, 170, 165, 155, 150, 160, 185, 210, 240, 275, 310, 325],
    },
    {
        "insight_id": "ins_linen_shirting",
        "name": "Handspun Linen-Cotton Shirting",
        "name_te": "చేనేత లినెన్-కాటన్ షర్టింగ్ వస్త్రం",
        "category": "Fabric",
        "material": "Linen-Cotton Blend",
        "recommended_colours": "Ivory, Charcoal, Olive, Sky Blue",
        "motif": "Slub Texture Weave",
        "required_loom": "Frame Loom",
        "required_skill": "Plain & Texture Weaving",
        "est_unit_cost": 780.0,
        "avg_market_price": 1650.0,
        "min_market_price": 1350.0,
        "max_market_price": 2100.0,
        "region": "Hyderabad, Bengaluru, Chennai",
        "season": "Summer & All-Season Menswear",
        "description": "Tailors report strong menswear demand for breathable handloom linen-cotton shirts.",
        "description_te": "వేసవి మరియు ఆఫీస్ వేర్ షర్టుల కోసం టైలర్ల నుండి లినెన్-కాటన్ వస్త్రానికి మంచి డిమాండ్ ఉంది.",
        "history": [210, 235, 290, 345, 380, 360, 330, 320, 335, 350, 340, 365],
    },
]


def seed_market_data() -> None:
    """Insert market insights and demand history if not already present."""
    with db_session() as conn:
        count_row = conn.execute("SELECT COUNT(*) AS cnt FROM market_insights").fetchone()
        if count_row and count_row["cnt"] > 0:
            return

        for item in MARKET_OPPORTUNITIES:
            conn.execute(
                """
                INSERT INTO market_insights (
                    insight_id, name, name_te, category, material,
                    recommended_colours, motif, required_loom, required_skill,
                    est_unit_cost, avg_market_price, min_market_price, max_market_price,
                    region, season, description, description_te
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["insight_id"],
                    item["name"],
                    item["name_te"],
                    item["category"],
                    item["material"],
                    item["recommended_colours"],
                    item["motif"],
                    item["required_loom"],
                    item["required_skill"],
                    item["est_unit_cost"],
                    item["avg_market_price"],
                    item["min_market_price"],
                    item["max_market_price"],
                    item["region"],
                    item["season"],
                    item["description"],
                    item["description_te"],
                ),
            )
            for idx, units in enumerate(item["history"]):
                conn.execute(
                    """
                    INSERT INTO market_demand_history (
                        insight_id, month_label, month_index, actual_units, avg_price
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        item["insight_id"],
                        MONTH_LABELS[idx],
                        idx + 1,
                        units,
                        item["avg_market_price"],
                    ),
                )


def seed_marketplace_catalog() -> None:
    """Seed weaver/tailor artisans and 36 realistic handloom models across all categories (Saree, Fabric, Dupatta, Stole)."""
    with db_session() as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if cnt >= 36:
            return

        now_iso = datetime.now(timezone.utc).isoformat()
        pw_hash, pw_salt = hash_password("Handloom@123")

        demo_users = [
            ("usr_demo_weaver1", "Srinivas Rao (Pochampally)", "9000000001", "te", "role_weaver"),
            ("usr_demo_weaver2", "Padma Devi (Gadwal)", "9000000002", "te", "role_weaver"),
            ("usr_demo_weaver3", "Lakshmi Narayana (Siddipet)", "9000000006", "te", "role_weaver"),
            ("usr_demo_weaver4", "Venkatesh Master (Mangalagiri)", "9000000007", "te", "role_weaver"),
            ("usr_demo_tailor1", "Kavitha Boutique & Tailors", "9000000003", "te", "role_tailor"),
            ("usr_demo_tailor2", "Ramesh Master Tailors", "9000000004", "en", "role_tailor"),
        ]
        for uid, name, phone, lang, role_id in demo_users:
            conn.execute(
                """
                INSERT OR IGNORE INTO users (
                    user_id, name, phone, email, password_hash, password_salt, language, role_id, created_at
                ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?)
                """,
                (uid, name, phone, pw_hash, pw_salt, lang, role_id, now_iso),
            )

        conn.execute(
            """
            INSERT OR IGNORE INTO weavers (
                weaver_id, skills, loom_type, materials, colours_available, budget, production_capacity, location
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "usr_demo_weaver1",
                "Ikat Tie & Dye, Double Ikat Weave",
                "Pit Loom",
                "Pure Silk, Mercerized Cotton",
                "Crimson, Peacock Teal, Turmeric Gold, Indigo",
                35000.0,
                14,
                "Pochampally, Telangana",
            ),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO weavers (
                weaver_id, skills, loom_type, materials, colours_available, budget, production_capacity, location
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "usr_demo_weaver2",
                "Zari Border Weaving, Checkered Weaving",
                "Pit Loom",
                "Cotton-Silk Blend, Organic Cotton",
                "Turmeric Gold, Maroon, Emerald, Ivory",
                28000.0,
                18,
                "Gadwal, Telangana",
            ),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO weavers (
                weaver_id, skills, loom_type, materials, colours_available, budget, production_capacity, location
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "usr_demo_weaver3",
                "Extra-Weft Gollabhama Motifs, Fine Cotton Weaving",
                "Pit Loom",
                "Organic Cotton, Tussar Silk",
                "Peacock Teal, Mustard, Crimson, Copper",
                26000.0,
                16,
                "Siddipet, Telangana",
            ),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO weavers (
                weaver_id, skills, loom_type, materials, colours_available, budget, production_capacity, location
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "usr_demo_weaver4",
                "Nizam Dobby Border, Fine Jamdani Weaving",
                "Frame Loom",
                "Mercerized Cotton, Linen-Cotton Blend, Pure Silk",
                "Indigo, Sage, Peach, Plum, Rose",
                32000.0,
                20,
                "Mangalagiri, Andhra Pradesh",
            ),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tailors (tailor_id, services, experience_years, location, portfolio_url)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "usr_demo_tailor1",
                "Blouse Stitching, Saree Fall & Pico, Custom Alterations",
                12,
                "Banjara Hills, Hyderabad",
                "https://kalavastra.local/kavitha-portfolio",
            ),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tailors (tailor_id, services, experience_years, location, portfolio_url)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "usr_demo_tailor2",
                "Kurta & Ethnic Wear, Mandarin Shirt, Cutting Optimization",
                15,
                "Hanamkonda, Warangal",
                "https://kalavastra.local/ramesh-tailors",
            ),
        )

        # 36 curated models across all 4 store categories (9 Sarees, 9 Fabrics, 9 Dupattas, 9 Stoles)
        starter_products = [
            # --- 9 SAREES ---
            ("prd_demo_ikat", "usr_demo_weaver1", "Pochampally Double Ikat Silk Saree", "పోచంపల్లి డబుల్ ఇక్కత్ పట్టు చీర",
             "Handwoven pure mulberry silk saree with geometric diamond ikat body and contrast zari pallu.", "Saree", "Pure Silk", 8450.0, 6, "Double Ikat Weave", "Crimson, Turmeric Gold, Peacock Teal", "Geometric Diamond Ikat"),
            ("prd_demo_gadwal", "usr_demo_weaver2", "Gadwal Temple Border Cotton-Silk Saree", "గద్వాల టెంపుల్ బార్డర్ కాటన్-పట్టు చీర",
             "Lightweight breathable cotton body paired with traditional Gadwal temple zari border.", "Saree", "Cotton-Silk Blend", 4750.0, 9, "Handloom Jacquard Weave", "Turmeric Gold, Maroon, Emerald", "Temple Spire Motif"),
            ("prd_demo_siddipet", "usr_demo_weaver3", "Siddipet Gollabhama Peacock Teal Saree", "సిద్దిపేట గొల్లభామ నెమలి రంగు చీర",
             "GI-tagged Siddipet handloom organic cotton saree featuring traditional Gollabhama extra-weft motifs.", "Saree", "Organic Cotton", 2850.0, 7, "Extra-Weft Motif Weave", "Peacock Teal, Crimson, Mustard", "Peacock Feather Butti"),
            ("prd_demo_narayanpet", "usr_demo_weaver2", "Narayanpet Maroon Temple Saree", "నారాయణపేట మెరూన్ టెంపుల్ చీర",
             "Crisp mercerized cotton Narayanpet weave with traditional checked body and vibrant temple border.", "Saree", "Mercerized Cotton", 2150.0, 12, "Checkered Handloom Weave", "Maroon, Mustard, Emerald", "Traditional Handloom Checks"),
            ("prd_saree_05", "usr_demo_weaver4", "Mangalagiri Pure Pattu Nizam Zari Saree", "మంగళగిరి నిజాం జరీ పట్టు చీర",
             "Authentic Mangalagiri pure silk saree woven with dense gold Nizam zari border and rich pallu.", "Saree", "Pure Silk", 6890.0, 8, "Nizam Border Weave", "Emerald, Turmeric Gold, Maroon", "Temple Spire Motif"),
            ("prd_saree_06", "usr_demo_weaver1", "Pochampally Telia Rumal Bridal Saree", "పోచంపల్లి తెలియా రుమాల్ పెళ్లి చీర",
             "Heritage oil-treated Telia Rumal diamond lattice silk saree in bridal ruby red and black.", "Saree", "Pure Silk", 9600.0, 5, "Double Ikat Weave", "Ruby, Ivory, Black", "Geometric Diamond Ikat"),
            ("prd_saree_07", "usr_demo_weaver4", "Venkatagiri Floral Jamdani Pastel Saree", "వెంకటగిరి పూల జామ్దానీ చీర",
             "Featherlight Venkatagiri cotton-silk saree inlaid with lotus floral Jamdani gold buttis.", "Saree", "Cotton-Silk Blend", 5400.0, 7, "Handloom Jacquard Weave", "Peach, Gold, Crimson", "Floral Lotus Jaal"),
            ("prd_saree_08", "usr_demo_weaver2", "Gadwal Bridal Purple Kumbham Zari Saree", "గద్వాల పర్పుల్ కుంభం జరీ పట్టు చీర",
             "Grand bridal silk Gadwal korvai saree with shimmering gold kumbham temple border.", "Saree", "Pure Silk", 11200.0, 4, "Korvai Temple Weave", "Plum, Turmeric Gold, Crimson", "Temple Spire Motif"),
            ("prd_saree_09", "usr_demo_weaver3", "Uppada Lightweight Tissue Floral Saree", "ఉప్పాడ టిష్యూ ఫ్లోరల్ పట్టు చీర",
             "Gossamer Uppada silk weave luminous with sky blue body and delicate silver-gold lotus motifs.", "Saree", "Mulberry Silk", 7950.0, 6, "Fine Jamdani Weave", "Sky Blue, Silver, Indigo", "Floral Lotus Jaal"),

            # --- 9 FABRICS ---
            ("prd_demo_kurta", "usr_demo_weaver4", "Mangalagiri Indigo Cotton Kurta Fabric (3m)", "మంగళగిరి ఇండిగో కాటన్ కుర్తా వస్త్రం",
             "Soft mercerized handloom cotton fabric ideal for custom kurtas and ethnic shirts.", "Fabric", "Mercerized Cotton", 1350.0, 16, "Nizam Border Weave", "Indigo, Ivory, Turmeric Gold", "Minimalist Woven Stripes"),
            ("prd_demo_linen", "usr_demo_weaver4", "Handspun Linen-Cotton Ivory Shirting (2.5m)", "చేనేత లినెన్-కాటన్ ఐవరీ షర్టింగ్ వస్త్రం",
             "Breathable summer handloom linen-cotton shirting fabric suited for custom shirts & kurtas.", "Fabric", "Linen-Cotton Blend", 1650.0, 14, "Slub Texture Weave", "Ivory, Indigo, Olive", "Minimalist Woven Stripes"),
            ("prd_fab_03", "usr_demo_weaver1", "Pochampally Ikat Navy Dress Material (3m)", "పోచంపల్లి ఇక్కత్ నేవీ డ్రెస్ మెటీరియల్",
             "Vibrant hand-tied Pochampally diamond ikat cotton-silk yardage ready for tailored kurtis or jackets.", "Fabric", "Cotton-Silk Blend", 2450.0, 11, "Double Ikat Weave", "Royal Blue, Gold, Crimson", "Geometric Diamond Ikat"),
            ("prd_fab_04", "usr_demo_weaver3", "Siddipet Organic Cotton Checks Yardage (3m)", "సిద్దిపేట ఆర్గానిక్ కాటన్ చెక్స్ వస్త్రం",
             "Soft breathable handspun cotton check cloth crafted for everyday tailored shirts and kurtas.", "Fabric", "Organic Cotton", 1490.0, 15, "Checkered Handloom Weave", "Sage, Copper, Ivory", "Traditional Handloom Checks"),
            ("prd_fab_05", "usr_demo_weaver2", "Gadwal Zari Brocade Blouse Fabric (1.2m)", "గద్వాల జరీ బ్రొకేడ్ బ్లౌజ్ వస్త్రం",
             "Rich pure mulberry silk brocade piece woven with lotus floral zari buttis for designer bridal blouses.", "Fabric", "Pure Silk", 1850.0, 18, "Brocade Weave", "Crimson, Turmeric Gold, Peacock Teal", "Floral Lotus Jaal"),
            ("prd_fab_06", "usr_demo_weaver3", "Natural Tussar Silk Olive Suiting (2.5m)", "టస్సర్ సిల్క్ ఆలివ్ సూటింగ్ వస్త్రం",
             "Textured raw Tussar silk fabric ideal for Mandarin jackets, sherwanis, and structured ethnic wear.", "Fabric", "Tussar Silk", 3200.0, 9, "Fine Silk Weave", "Olive, Copper, Charcoal", "Minimalist Woven Stripes"),
            ("prd_fab_07", "usr_demo_weaver4", "Ponduru Khadi Charcoal Fine Shirting (2.5m)", "పొందూరు ఖాదీ చార్‌కోల్ షర్టింగ్ వస్త్రం",
             "Ultra-fine handspun Ponduru khadi cotton shirting renowned for feather-soft drape.", "Fabric", "Organic Cotton", 2100.0, 10, "Fine Khadi Weave", "Charcoal, Silver, White", "Minimalist Woven Stripes"),
            ("prd_fab_08", "usr_demo_weaver1", "Pochampally Mustard Ikat Kurti Fabric (2.5m)", "పోచంపల్లి పసుపు ఇక్కత్ కుర్తీ వస్త్రం",
             "Warm mustard yellow & maroon double-ikat handloom cotton cloth tailored for festive kurtis.", "Fabric", "Mercerized Cotton", 1780.0, 13, "Double Ikat Weave", "Mustard, Maroon, Ivory", "Geometric Diamond Ikat"),
            ("prd_fab_09", "usr_demo_weaver2", "Gadwal Emerald Silk-Cotton Gown Yardage (3.5m)", "గద్వాల ఎమరాల్డ్ గౌన్ వస్త్రం",
             "Lustrous emerald silk-cotton running yardage with temple gold selvedge for Anarkalis & lehengas.", "Fabric", "Cotton-Silk Blend", 3450.0, 8, "Handloom Jacquard Weave", "Emerald, Gold, Ruby", "Temple Spire Motif"),

            # --- 9 DUPATTAS ---
            ("prd_demo_dupatta", "usr_demo_weaver2", "Gadwal Zari Floral Brocade Dupatta", "గద్వాల జరీ ఫ్లోరల్ బ్రొకేడ్ దుపట్టా",
             "Festive mulberry silk-cotton dupatta with woven floral lotus motifs and tassel edge.", "Dupatta", "Cotton-Silk Blend", 2950.0, 8, "Brocade Weave", "Emerald, Turmeric Gold, Crimson", "Floral Lotus Jaal"),
            ("prd_dup_02", "usr_demo_weaver1", "Pochampally Crimson Diamond Ikat Dupatta", "పోచంపల్లి క్రిమ్సన్ ఇక్కత్ దుపట్టా",
             "Statement silk-cotton ikat dupatta highlighted with diamond geometry and golden zari bands.", "Dupatta", "Pure Silk", 3450.0, 7, "Double Ikat Weave", "Crimson, Gold, Indigo", "Geometric Diamond Ikat"),
            ("prd_dup_03", "usr_demo_weaver4", "Venkatagiri Ivory & Gold Jamdani Dupatta", "వెంకటగిరి ఐవరీ గోల్డ్ జామ్దానీ దుపట్టా",
             "Handwoven sheer ivory dupatta delicately embellished with gold floral Jamdani motifs.", "Dupatta", "Cotton-Silk Blend", 2650.0, 10, "Fine Jamdani Weave", "Ivory, Turmeric Gold, Rose", "Floral Lotus Jaal"),
            ("prd_dup_04", "usr_demo_weaver3", "Tussar Indigo Handwoven Zari Pallu Dupatta", "టస్సర్ ఇండిగో జరీ దుపట్టా",
             "Warm handspun Tussar silk dupatta with deep indigo border stripes and peacock buttis.", "Dupatta", "Tussar Silk", 3150.0, 6, "Fine Silk Weave", "Indigo, Mustard, Terracotta", "Peacock Feather Butti"),
            ("prd_dup_05", "usr_demo_weaver4", "Mangalagiri Terracotta Zari Stripe Dupatta", "మంగళగిరి టెర్రకోట జరీ దుపట్టా",
             "Crisp mercerized Mangalagiri cotton dupatta with earthy terracotta body and Nizam gold border.", "Dupatta", "Mercerized Cotton", 1450.0, 14, "Nizam Border Weave", "Terracotta, Gold, Ivory", "Minimalist Woven Stripes"),
            ("prd_dup_06", "usr_demo_weaver3", "Siddipet Gollabhama Peacock Teal Dupatta", "సిద్దిపేట గొల్లభామ నెమలి దుపట్టా",
             "Handwoven peacock teal organic cotton dupatta finished with intricate extra-weft border.", "Dupatta", "Organic Cotton", 1680.0, 11, "Extra-Weft Motif Weave", "Peacock Teal, Mustard, Crimson", "Peacock Feather Butti"),
            ("prd_dup_07", "usr_demo_weaver2", "Narayanpet Maroon Festive Temple Dupatta", "నారాయణపేట మెరూన్ టెంపుల్ దుపట్టా",
             "Classic Narayanpet handloom dupatta with bold checks and golden temple spire trim.", "Dupatta", "Mercerized Cotton", 1320.0, 15, "Checkered Handloom Weave", "Maroon, Gold, Emerald", "Traditional Handloom Checks"),
            ("prd_dup_08", "usr_demo_weaver1", "Pochampally Plum & Rose Silk Dupatta", "పోచంపల్లి ప్లమ్ రోజ్ పట్టు దుపట్టా",
             "Rich mulberry silk evening dupatta blending plum purple diamond ikat and rose zari weave.", "Dupatta", "Mulberry Silk", 3650.0, 5, "Double Ikat Weave", "Plum, Gold, Rose", "Geometric Diamond Ikat"),
            ("prd_dup_09", "usr_demo_weaver4", "Chanderi-Style Sage Green Lotus Zari Dupatta", "సేజ్ గ్రీన్ తామరపూల జరీ దుపట్టా",
             "Breezy sage green silk-cotton dupatta sprinkled with miniature lotus motifs and temple zari.", "Dupatta", "Cotton-Silk Blend", 2490.0, 9, "Handloom Jacquard Weave", "Sage, Turmeric Gold, Ivory", "Floral Lotus Jaal"),

            # --- 9 STOLES ---
            ("prd_demo_tussar", "usr_demo_weaver3", "Tussar Silk Terracotta Woven Stole", "టస్సర్ సిల్క్ టెర్రకోట చేనేత స్టోల్",
             "Natural handspun Tussar silk stole with indigo & terracotta minimalist border stripes.", "Stole", "Tussar Silk", 1950.0, 10, "Fine Silk Weave", "Terracotta, Ivory, Indigo", "Minimalist Woven Stripes"),
            ("prd_sto_02", "usr_demo_weaver1", "Pochampally Indigo Diamond Silk Stole", "పోచంపల్లి ఇండిగో డైమండ్ పట్టు స్టోల్",
             "Contemporary pure silk stole with crisp indigo-white ikat diamonds and knotted tassels.", "Stole", "Pure Silk", 2250.0, 9, "Double Ikat Weave", "Indigo, Gold, White", "Geometric Diamond Ikat"),
            ("prd_sto_03", "usr_demo_weaver4", "Ponduru Charcoal Khadi Minimalist Stole", "పొందూరు ఖాదీ చార్‌కోల్ స్టోల్",
             "Refined handspun khadi stole dyed in earthy charcoal with woven silver border lines.", "Stole", "Organic Cotton", 1180.0, 16, "Fine Khadi Weave", "Charcoal, Silver, Ecru", "Minimalist Woven Stripes"),
            ("prd_sto_04", "usr_demo_weaver2", "Mulberry Rose Lotus Woven Handloom Stole", "మల్బరీ రోజ్ తామరపూల స్టోల్",
             "Lustrous rose pink mulberry silk stole adorned with scattered gold lotus floral buttis.", "Stole", "Mulberry Silk", 2400.0, 8, "Handloom Jacquard Weave", "Rose, Turmeric Gold, Maroon", "Floral Lotus Jaal"),
            ("prd_sto_05", "usr_demo_weaver2", "Mustard Gold Temple-Border Festive Stole", "పసుపు బంగారు టెంపుల్ బార్డర్ స్టోల్",
             "Warm mustard cotton-silk stole framed with crisp Gadwal temple zari border.", "Stole", "Cotton-Silk Blend", 1590.0, 12, "Temple Zari Weave", "Mustard, Maroon, Gold", "Temple Spire Motif"),
            ("prd_sto_06", "usr_demo_weaver4", "Olive Linen-Cotton Slub Texture Stole", "ఆలివ్ లినెన్-కాటన్ స్టోల్",
             "All-season breathable olive linen-cotton wrap featuring subtle handspun yarn texture.", "Stole", "Linen-Cotton Blend", 1250.0, 14, "Slub Texture Weave", "Olive, Ivory, Copper", "Minimalist Woven Stripes"),
            ("prd_sto_07", "usr_demo_weaver1", "Royal Blue Ikat Geometric Evening Stole", "రాయల్ బ్లూ ఇక్కత్ స్టోల్",
             "Rich royal blue silk-cotton ikat wrap suited for both western jackets and ethnic kurtas.", "Stole", "Cotton-Silk Blend", 1850.0, 10, "Double Ikat Weave", "Royal Blue, Silver, Indigo", "Geometric Diamond Ikat"),
            ("prd_sto_08", "usr_demo_weaver3", "Magenta Gollabhama Peacock Motif Stole", "మెజెంటా గొల్లభామ నెమలి స్టోల్",
             "Vibrant magenta handwoven stole finished with traditional Siddipet peacock feather borders.", "Stole", "Organic Cotton", 1420.0, 11, "Extra-Weft Motif Weave", "Magenta, Gold, Teal", "Peacock Feather Butti"),
            ("prd_sto_09", "usr_demo_weaver3", "Natural Ecru Unbleached Copper-Zari Stole", "సహజ ఏక్రూ కాపర్-జరీ ఖాదీ స్టోల్",
             "Chemical-free natural ecru organic cotton wrap woven with warm antique copper zari stripes.", "Stole", "Organic Cotton", 1290.0, 15, "Fine Khadi Weave", "Ecru, Copper, Charcoal", "Minimalist Woven Stripes"),
        ]

        for (
            pid,
            wid,
            name,
            name_te,
            desc,
            cat,
            mat,
            price,
            stock,
            pat,
            cols,
            motif,
        ) in starter_products:
            custom_png = generative_design.DESIGN_STORAGE_DIR / f"{pid}.png"
            if custom_png.is_file() and custom_png.stat().st_size > 0:
                img_url = f"/storage/designs/{pid}.png"
            else:
                img_url = _render_procedural_textile_png(
                    pid,
                    name,
                    {
                        "category": cat,
                        "colour_palette": cols,
                        "motif": motif,
                        "pattern": pat,
                        "border_style": "Zari Temple Border",
                        "pallu_style": "Woven Pallu",
                    },
                )
            existing = conn.execute("SELECT product_id FROM products WHERE product_id = ?", (pid,)).fetchone()
            if existing:
                conn.execute("UPDATE products SET image_url = ? WHERE product_id = ?", (img_url, pid))
                continue
            conn.execute(
                """
                INSERT OR IGNORE INTO products (
                    product_id, weaver_id, name, name_te, description, category, material,
                    price, stock, status, pattern, colour_palette, motif, image_url, generated_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Available', ?, ?, ?, ?, 'SampleCatalog', ?)
                """,
                (pid, wid, name, name_te, desc, cat, mat, price, stock, pat, cols, motif, img_url, now_iso),
            )

        # Seed a sample verified shopper user & starter product reviews
        conn.execute(
            """
            INSERT OR IGNORE INTO users (
                user_id, name, phone, email, password_hash, password_salt, language, role_id, created_at
            ) VALUES (?, ?, ?, NULL, ?, ?, 'te', 'role_customer', ?)
            """,
            ("usr_demo_cust1", "Sravani Reddy", "9000000005", pw_hash, pw_salt, now_iso),
        )
        conn.execute(
            "INSERT OR IGNORE INTO customers (customer_id, preferences) VALUES (?, ?)",
            ("usr_demo_cust1", "Pochampally Ikat, Gadwal Zari"),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO reviews (review_id, product_id, customer_id, rating, comment, created_at)
            VALUES (?, ?, ?, 5, ?, ?)
            """,
            (
                "rev_demo_1",
                "prd_demo_ikat",
                "usr_demo_cust1",
                "Authentic Pochampally silk quality and rich zari border! Delivered right on time.",
                now_iso,
            ),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO reviews (review_id, product_id, customer_id, rating, comment, created_at)
            VALUES (?, ?, ?, 5, ?, ?)
            """,
            (
                "rev_demo_2",
                "prd_demo_gadwal",
                "usr_demo_cust1",
                "Very comfortable cotton body with glowing temple border. Worth every rupee.",
                now_iso,
            ),
        )
