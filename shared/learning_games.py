from flask import redirect, url_for


def _redirect_to_game_menu(category):
    return redirect(url_for(f"{category}_main"))


def _redirect_to_letters_round_menu(difficulty):
    return redirect(url_for(f"{difficulty}letters"))


def register_legacy_game_routes(app, render_react):
    @app.route('/colors')
    def colors_main():
        return render_react("Colors | Choose Difficulty", body_class="color-game-page")

    @app.route('/colors/easycolors')
    def easycolors():
        return render_react("Easy Colors | Choose Round", body_class="color-game-page")

    @app.route('/colors/easy/1')
    def colors_easy_round1():
        return render_react("Easy Colors | Round 1", body_class="color-game-page")

    @app.route('/colors/easy/2')
    def colors_easy_round2():
        return render_react("Easy Colors | Round 2", body_class="color-game-page")

    @app.route('/colors/easy/3')
    def colors_easy_round3():
        return render_react("Easy Colors | Round 3", body_class="color-game-page")

    @app.route('/colors/mediumcolors')
    def mediumcolors():
        return render_react("Medium Colors | Choose Round", body_class="color-game-page")

    @app.route('/colors/medium_round1')
    def medium_round1():
        return render_react("Medium Colors | Round 1", body_class="color-game-page")

    @app.route('/colors/medium_round2')
    def medium_round2():
        return render_react("Medium Colors | Round 2", body_class="color-game-page")

    @app.route('/colors/medium_round3')
    def medium_round3():
        return render_react("Medium Colors | Round 3", body_class="color-game-page")

    @app.route('/colors/hardcolors')
    def hardcolors():
        return render_react("Hard Colors | Choose Round", body_class="color-game-page")

    @app.route('/colors/hard_round1')
    def hard_round1():
        return render_react("Hard Colors | Round 1", body_class="color-game-page")

    @app.route('/colors/hard_round2')
    def hard_round2():
        return render_react("Hard Colors | Round 2", body_class="color-game-page")

    @app.route('/colors/hard_round3')
    def hard_round3():
        return render_react("Hard Colors | Round 3", body_class="color-game-page")

    @app.route('/colors/extremecolors')
    def extremecolors():
        return render_react("Extreme Colors | Choose Round", body_class="color-game-page")

    @app.route('/colors/extreme_round1')
    def extreme_round1():
        return render_react("Extreme Colors | Round 1", body_class="color-game-page")

    @app.route('/colors/extreme_round2')
    def extreme_round2():
        return render_react("Extreme Colors | Round 2", body_class="color-game-page")

    @app.route('/colors/extreme_round3')
    def extreme_round3():
        return render_react("Extreme Colors | Round 3", body_class="color-game-page")

    @app.route('/shapes')
    def shapes_main():
        return render_react("Shapes | Choose Difficulty", body_class="game-menu-page")

    @app.route('/shapes/easyshapes')
    def easyshapes():
        return render_react("Easy Shapes | Choose Round", body_class="game-menu-page")

    @app.route('/shapes/easyshapes_r1')
    def easyshapes_r1():
        return render_react("Easy Shapes | Round 1", body_class="game-menu-page")

    @app.route('/shapes/easyshapes_r2')
    def easyshapes_r2():
        return render_react("Easy Shapes | Round 2", body_class="game-menu-page")

    @app.route('/shapes/easyshapes_r3')
    def easyshapes_r3():
        return render_react("Easy Shapes | Round 3", body_class="game-menu-page")

    @app.route('/shapes/mediumshapes')
    def mediumshapes():
        return render_react("Medium Shapes | Choose Round", body_class="game-menu-page")

    @app.route('/shapes/mediumshapes_r1')
    def mediumshapes_r1():
        return render_react("Medium Shapes | Round 1", body_class="game-menu-page")

    @app.route('/shapes/mediumshapes_r2')
    def mediumshapes_r2():
        return render_react("Medium Shapes | Round 2", body_class="game-menu-page")

    @app.route('/shapes/mediumshapes_r3')
    def mediumshapes_r3():
        return render_react("Medium Shapes | Round 3", body_class="game-menu-page")

    @app.route('/shapes/hardshapes')
    def hardshapes():
        return render_react("Hard Shapes | Choose Round", body_class="game-menu-page")

    @app.route('/shapes/hardshapes_r1')
    def hardshapes_r1():
        return render_react("Hard Shapes | Round 1", body_class="game-menu-page")

    @app.route('/shapes/hardshapes_r2')
    def hardshapes_r2():
        return render_react("Hard Shapes | Round 2", body_class="game-menu-page")

    @app.route('/shapes/hardshapes_r3')
    def hardshapes_r3():
        return render_react("Hard Shapes | Round 3", body_class="game-menu-page")

    @app.route('/shapes/extremeshapes')
    def extremeshapes():
        return render_react("Extreme Shapes | Choose Round", body_class="game-menu-page")

    @app.route('/shapes/extremeshapes_r1')
    def extremeshapes_r1():
        return render_react("Extreme Shapes | Round 1", body_class="game-menu-page")

    @app.route('/shapes/extremeshapes_r2')
    def extremeshapes_r2():
        return render_react("Extreme Shapes | Round 2", body_class="game-menu-page")

    @app.route('/shapes/extremeshapes_r3')
    def extremeshapes_r3():
        return render_react("Extreme Shapes | Round 3", body_class="game-menu-page")

    @app.route('/letters')
    def letters_main():
        return render_react("Letters | Choose Difficulty", body_class="game-menu-page")

    @app.route('/letters/easyletters')
    def easyletters():
        return render_react("Easy Letters | Choose Round", body_class="game-menu-page")

    @app.route('/letters/easyletters_r1')
    def easyletters_r1():
        return render_react("Easy Letters | Round 1", body_class="game-menu-page")

    @app.route('/letters/easyletters_r2')
    def easyletters_r2():
        return render_react("Easy Letters | Round 2", body_class="game-menu-page")

    @app.route('/letters/easyletters_r3')
    def easyletters_r3():
        return render_react("Easy Letters | Round 3", body_class="game-menu-page")

    @app.route('/letters/mediumletters')
    def mediumletters():
        return render_react("Medium Letters | Choose Round", body_class="game-menu-page")

    @app.route('/letters/mediumletters_r1')
    def mediumletters_r1():
        return render_react("Medium Letters | Round 1", body_class="game-menu-page")

    @app.route('/letters/mediumletters_r2')
    def mediumletters_r2():
        return render_react("Medium Letters | Round 2", body_class="game-menu-page")

    @app.route('/letters/mediumletters_r3')
    def mediumletters_r3():
        return render_react("Medium Letters | Round 3", body_class="game-menu-page")

    @app.route('/letters/hardletters')
    def hardletters():
        return render_react("Hard Letters | Choose Round", body_class="game-menu-page")

    @app.route('/letters/hardletters_r1')
    def hardletters_r1():
        return render_react("Hard Letters | Round 1", body_class="game-menu-page")

    @app.route('/letters/hardletters_r2')
    def hardletters_r2():
        return render_react("Hard Letters | Round 2", body_class="game-menu-page")

    @app.route('/letters/hardletters_r3')
    def hardletters_r3():
        return render_react("Hard Letters | Round 3", body_class="game-menu-page")

    @app.route('/letters/extremeletters')
    def extremeletters():
        return render_react("Extreme Letters | Choose Round", body_class="game-menu-page")

    @app.route('/letters/extremeletters_r1')
    def extremeletters_r1():
        return render_react("Extreme Letters | Round 1", body_class="game-menu-page")

    @app.route('/letters/extremeletters_r2')
    def extremeletters_r2():
        return render_react("Extreme Letters | Round 2", body_class="game-menu-page")

    @app.route('/letters/extremeletters_r3')
    def extremeletters_r3():
        return render_react("Extreme Letters | Round 3", body_class="game-menu-page")

    @app.route('/animals')
    def animals_main():
        return render_react("Animals | Choose Difficulty", body_class="game-menu-page")

    @app.route('/fruitsveg')
    def fruitsveg_main():
        return render_react("Fruits & Vegetables | Choose Difficulty", body_class="game-menu-page")

    @app.route('/daysmonths')
    def daysmonths_main():
        return render_react("Days & Months | Choose Difficulty", body_class="game-menu-page")

    @app.route('/weather')
    def weather_main():
        return render_react("Weather | Choose Difficulty", body_class="game-menu-page")

    @app.route('/opposites')
    def opposites_main():
        return render_react("Opposites | Choose Difficulty", body_class="game-menu-page")

    @app.route('/numbers')
    def numbers_main():
        return render_react("Numbers | Choose Difficulty", body_class="game-menu-page")

    @app.route('/bodyparts')
    def bodyparts_main():
        return render_react("Body Parts | Choose Difficulty", body_class="game-menu-page")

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
