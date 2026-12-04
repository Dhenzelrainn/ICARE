from flask import redirect, url_for


def _redirect_to_game_menu(category):
    return redirect(url_for(f"{category}_main"))


def _redirect_to_letters_round_menu(difficulty):
    return redirect(url_for(f"{difficulty}letters"))


def register_legacy_game_routes(app, render_react):
    categories = (
        ("animals", "animals", "Animals"),
        ("bodyparts", "body", "Body Parts"),
        ("daysmonths", "days", "Days & Months"),
        ("fruitsveg", "fruits", "Fruits & Vegetables"),
        ("numbers", "numbers", "Numbers"),
        ("opposites", "opp", "Opposites"),
        ("weather", "weather", "Weather"),
    )

    for category, filename_suffix, label in categories:
        if category != "bodyparts":
            # Legacy Back and Exit controls use a relative .html menu URL.
            app.add_url_rule(
                f"/{category}/{category}.html",
                endpoint=f"game_{category}_menu_alias",
                view_func=_redirect_to_game_menu,
                defaults={"category": category},
                methods=["GET"],
            )

        for difficulty in ("easy", "medium", "hard", "extreme"):
            difficulty_stem = f"{difficulty}{filename_suffix}"
            app.add_url_rule(
                f"/{category}/{difficulty_stem}.html",
                endpoint=f"game_{category}_{difficulty_stem}",
                view_func=render_react,
                defaults={
                    "title": f"{difficulty.title()} {label} | Choose Round",
                    "body_class": "game-menu-page",
                },
            )
            for round_suffix in ("_r1", "_r2", "_r3"):
                page = f"{difficulty_stem}{round_suffix}"
                app.add_url_rule(
                    f"/{category}/{page}.html",
                    endpoint=f"game_{category}_{page}",
                    view_func=render_react,
                    defaults={
                        "title": f"{difficulty.title()} {label} | Round {round_suffix[-1]}",
                        "body_class": "game-menu-page",
                    },
                    methods=["GET"],
                )

    for difficulty in ("medium", "hard", "extreme"):
        app.add_url_rule(
            f"/letters/{difficulty}letters.html",
            endpoint=f"{difficulty}_letters_menu_alias",
            view_func=_redirect_to_letters_round_menu,
            defaults={"difficulty": difficulty},
        )
