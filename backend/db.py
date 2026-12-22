"""Database initialization and helper utilities for the Handloom AI Platform."""

import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("HANDLOOM_DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = DATA_DIR / "handloom_platform.db"


def get_connection() -> sqlite3.Connection:
    """Create a SQLite connection with foreign keys and dict-like row access."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session():
    """Context manager that commits on success and rolls back on error."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Initialize relational tables matching the Stage-1 ER Diagram & Data Dictionary."""
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS roles (
                role_id TEXT PRIMARY KEY,
                role_name TEXT UNIQUE NOT NULL,
                description TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'te',
                role_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(phone, role_id),
                FOREIGN KEY (role_id) REFERENCES roles(role_id)
            );

            CREATE TABLE IF NOT EXISTS weavers (
                weaver_id TEXT PRIMARY KEY,
                skills TEXT DEFAULT '',
                loom_type TEXT DEFAULT '',
                materials TEXT DEFAULT '',
                colours_available TEXT DEFAULT '',
                budget REAL DEFAULT 0.0,
                production_capacity INTEGER DEFAULT 0,
                location TEXT DEFAULT '',
                FOREIGN KEY (weaver_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS tailors (
                tailor_id TEXT PRIMARY KEY,
                services TEXT DEFAULT '',
                experience_years INTEGER DEFAULT 0,
                location TEXT DEFAULT '',
                portfolio_url TEXT DEFAULT '',
                FOREIGN KEY (tailor_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                measurements TEXT DEFAULT '{}',
                preferences TEXT DEFAULT '',
                FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS otp_codes (
                otp_id TEXT PRIMARY KEY,
                phone TEXT NOT NULL,
                role_id TEXT NOT NULL,
                otp_hash TEXT NOT NULL,
                purpose TEXT NOT NULL DEFAULT 'password_reset',
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                role_id TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS weaving_resources (
                resource_id TEXT PRIMARY KEY,
                weaver_id TEXT NOT NULL,
                material TEXT NOT NULL DEFAULT '',
                colour TEXT NOT NULL DEFAULT '',
                loom_type TEXT NOT NULL DEFAULT '',
                capacity INTEGER NOT NULL DEFAULT 0,
                budget REAL NOT NULL DEFAULT 0.0,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (weaver_id) REFERENCES weavers(weaver_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS market_insights (
                insight_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                name_te TEXT NOT NULL,
                category TEXT NOT NULL,
                material TEXT NOT NULL,
                recommended_colours TEXT NOT NULL,
                motif TEXT NOT NULL,
                required_loom TEXT NOT NULL,
                required_skill TEXT NOT NULL,
                est_unit_cost REAL NOT NULL,
                avg_market_price REAL NOT NULL,
                min_market_price REAL NOT NULL,
                max_market_price REAL NOT NULL,
                region TEXT NOT NULL,
                season TEXT NOT NULL,
                description TEXT NOT NULL,
                description_te TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS market_demand_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                insight_id TEXT NOT NULL,
                month_label TEXT NOT NULL,
                month_index INTEGER NOT NULL,
                actual_units INTEGER NOT NULL,
                avg_price REAL NOT NULL,
                FOREIGN KEY (insight_id) REFERENCES market_insights(insight_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS feasibility_analysis (
                analysis_id TEXT PRIMARY KEY,
                weaver_id TEXT NOT NULL,
                insight_id TEXT NOT NULL,
                feasibility_status TEXT NOT NULL,
                score INTEGER NOT NULL,
                matched_factors TEXT NOT NULL,
                missing_factors TEXT NOT NULL,
                notes TEXT NOT NULL,
                notes_te TEXT NOT NULL,
                alternative_insight_id TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (weaver_id) REFERENCES weavers(weaver_id) ON DELETE CASCADE,
                FOREIGN KEY (insight_id) REFERENCES market_insights(insight_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS products (
                product_id TEXT PRIMARY KEY,
                weaver_id TEXT NOT NULL,
                name TEXT NOT NULL,
                name_te TEXT DEFAULT '',
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                material TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'Available',
                pattern TEXT DEFAULT '',
                colour_palette TEXT DEFAULT '',
                motif TEXT DEFAULT '',
                image_url TEXT DEFAULT '',
                generated_by TEXT NOT NULL DEFAULT 'Manual',
                created_at TEXT NOT NULL,
                FOREIGN KEY (weaver_id) REFERENCES weavers(weaver_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ai_generated_designs (
                ai_design_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                product_id TEXT,
                prompt TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Saree',
                pattern TEXT NOT NULL DEFAULT '',
                motif TEXT NOT NULL DEFAULT '',
                border_style TEXT NOT NULL DEFAULT '',
                pallu_style TEXT NOT NULL DEFAULT '',
                colour_palette TEXT NOT NULL DEFAULT '',
                model_used TEXT NOT NULL,
                image_url TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Draft',
                parent_design_id TEXT,
                metadata_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS recommendations (
                recommendation_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                product_id TEXT,
                insight_id TEXT,
                agent_run_id TEXT,
                title TEXT NOT NULL,
                reason TEXT NOT NULL,
                reason_te TEXT DEFAULT '',
                factors_json TEXT DEFAULT '[]',
                approval_status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                weaver_id TEXT,
                tailor_id TEXT,
                total_amount REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                customization_notes TEXT DEFAULT '',
                tailoring_instructions TEXT DEFAULT '',
                measurements_json TEXT DEFAULT '{}',
                shipping_address TEXT DEFAULT '',
                order_date TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
                FOREIGN KEY (weaver_id) REFERENCES weavers(weaver_id) ON DELETE SET NULL,
                FOREIGN KEY (tailor_id) REFERENCES tailors(tailor_id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS order_items (
                order_item_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS enquiries (
                enquiry_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                artisan_id TEXT NOT NULL,
                product_id TEXT,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                reply TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Open',
                created_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (artisan_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS reviews (
                review_id TEXT PRIMARY KEY,
                product_id TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                rating INTEGER NOT NULL,
                comment TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS loom_monitoring (
                monitor_id TEXT PRIMARY KEY,
                weaver_id TEXT NOT NULL,
                monitor_type TEXT NOT NULL,
                filename TEXT DEFAULT '',
                anomaly_detected INTEGER NOT NULL DEFAULT 0,
                condition_label TEXT NOT NULL,
                confidence REAL NOT NULL,
                metrics_json TEXT DEFAULT '{}',
                guidance TEXT NOT NULL,
                guidance_te TEXT DEFAULT '',
                media_url TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (weaver_id) REFERENCES weavers(weaver_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS cutting_layouts (
                layout_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                garment_type TEXT NOT NULL,
                fabric_width_cm REAL NOT NULL,
                fabric_length_cm REAL NOT NULL,
                utilization_pct REAL NOT NULL,
                waste_pct REAL NOT NULL,
                pieces_json TEXT NOT NULL,
                placements_json TEXT NOT NULL,
                svg_preview TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS avatars (
                avatar_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                product_id TEXT,
                ai_design_id TEXT,
                garment_style TEXT NOT NULL,
                colour_hex TEXT NOT NULL,
                measurements_json TEXT NOT NULL,
                preview_url TEXT NOT NULL,
                approved INTEGER NOT NULL DEFAULT 0,
                limitations_note TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS agent_runs (
                run_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                goal TEXT NOT NULL,
                selected_agents TEXT NOT NULL,
                state_json TEXT NOT NULL,
                final_output_json TEXT NOT NULL,
                status TEXT NOT NULL,
                requires_approval INTEGER NOT NULL DEFAULT 0,
                approved INTEGER NOT NULL DEFAULT 0,
                duration_ms INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS notifications (
                notification_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'system',
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                log_id TEXT PRIMARY KEY,
                user_id TEXT,
                action TEXT NOT NULL,
                entity TEXT NOT NULL,
                entity_id TEXT DEFAULT '',
                details_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cart_items (
                cart_item_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                product_id TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                customization_notes TEXT DEFAULT '',
                tailor_id TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(customer_id, product_id),
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS wishlist_items (
                wishlist_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                product_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(customer_id, product_id),
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS support_messages (
                message_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                message TEXT NOT NULL,
                provider TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS direct_chats (
                chat_msg_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                tailor_id TEXT NOT NULL,
                sender_role TEXT NOT NULL,
                sender_id TEXT NOT NULL,
                sender_phone TEXT NOT NULL,
                recipient_phone TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
                FOREIGN KEY (tailor_id) REFERENCES tailors(tailor_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS order_tracking_events (
                event_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                tracking_id TEXT NOT NULL,
                status TEXT NOT NULL,
                actor_role TEXT NOT NULL DEFAULT 'system',
                actor_name TEXT DEFAULT '',
                note TEXT DEFAULT '',
                location TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sms_notification_history (
                notification_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                order_id TEXT NOT NULL,
                mobile_number TEXT NOT NULL,
                message_type TEXT NOT NULL,
                message_content TEXT NOT NULL,
                sent_timestamp TEXT NOT NULL,
                delivery_status TEXT NOT NULL,
                provider_response TEXT NOT NULL,
                provider_name TEXT NOT NULL DEFAULT 'Local-DLT-Gateway',
                dlt_template_id TEXT DEFAULT '',
                retry_count INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
                FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS return_exchange_requests (
                request_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                request_type TEXT NOT NULL,
                reason TEXT NOT NULL,
                details TEXT DEFAULT '',
                exchange_product_id TEXT DEFAULT '',
                exchange_preference TEXT DEFAULT '',
                refund_method TEXT DEFAULT '',
                refund_amount REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Requested',
                resolution_note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_products_weaver ON products(weaver_id);
            CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
            CREATE INDEX IF NOT EXISTS idx_orders_tailor ON orders(tailor_id);
            CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read);
            CREATE INDEX IF NOT EXISTS idx_agent_runs_user ON agent_runs(user_id);
            CREATE INDEX IF NOT EXISTS idx_cart_customer ON cart_items(customer_id);
            CREATE INDEX IF NOT EXISTS idx_wishlist_customer ON wishlist_items(customer_id);
            CREATE INDEX IF NOT EXISTS idx_support_customer ON support_messages(customer_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_direct_chats_pair ON direct_chats(customer_id, tailor_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_tracking_events_order ON order_tracking_events(order_id, created_at);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_sms_unique_order_status ON sms_notification_history(order_id, message_type);
            CREATE INDEX IF NOT EXISTS idx_sms_history_customer ON sms_notification_history(customer_id, sent_timestamp);
            CREATE INDEX IF NOT EXISTS idx_return_req_order ON return_exchange_requests(order_id);
            CREATE INDEX IF NOT EXISTS idx_return_req_customer ON return_exchange_requests(customer_id);
            """
        )

        # Ensure no historical AI orchestrator prompts or agent execution logs are retained
        conn.execute("DELETE FROM agent_runs")

        # Safe column migration for existing orders and users tables
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(orders)").fetchall()]
        if "payment_method" not in cols:
            conn.execute("ALTER TABLE orders ADD COLUMN payment_method TEXT DEFAULT 'COD'")
        if "tracking_id" not in cols:
            conn.execute("ALTER TABLE orders ADD COLUMN tracking_id TEXT DEFAULT ''")
        if "sms_consent" not in cols:
            conn.execute("ALTER TABLE orders ADD COLUMN sms_consent INTEGER NOT NULL DEFAULT 1")

        user_cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
        if "phone_verified" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN phone_verified INTEGER NOT NULL DEFAULT 0")
        if "sms_consent" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN sms_consent INTEGER NOT NULL DEFAULT 1")

        # Backfill unique tracking_id for any legacy orders created before tracking module
        legacy_orders = conn.execute("SELECT order_id FROM orders WHERE tracking_id IS NULL OR tracking_id = ''").fetchall()
        for lo in legacy_orders:
            suffix = lo["order_id"].split("_")[-1][:8].upper()
            conn.execute("UPDATE orders SET tracking_id = ? WHERE order_id = ?", (f"KLVTRK-{suffix}", lo["order_id"]))
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_tracking_id ON orders(tracking_id)")

        # Seed default roles matching Stage-1 thesis (Customer, Tailor, Handloom Weaver)
        default_roles = [
            (
                "role_customer",
                "customer",
                "Customer browsing handloom designs, virtual fitting, and custom tailoring",
            ),
            (
                "role_tailor",
                "tailor",
                "Tailor offering garment matching, alterations, and cutting optimization",
            ),
            (
                "role_weaver",
                "weaver",
                "Handloom Weaver producing fabrics with AI design & market intelligence",
            ),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO roles (role_id, role_name, description)
            VALUES (?, ?, ?)
            """,
            default_roles,
        )
