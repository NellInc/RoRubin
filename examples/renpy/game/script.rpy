define config.name = "Last Sailing"
define config.has_sound = False
define config.has_music = False
define config.has_voice = False
define config.save_directory = None

init python:
    def choose_port(state, options, outcome=None):
        import os, json
        folder = os.environ.get("RORUBIN_SESSION")
        if not folder:
            if outcome:
                return None
            return renpy.display_menu([(label, key) for key, label in options.items()])
        if store.moves:
            picked = store.moves.pop(0)
            if picked not in options:
                renpy.quit(relaunch=False, status=2)
            return picked
        with open(os.path.join(folder,"state.json"), "w") as f:
            json.dump(dict(state=state,actions=options,end=outcome),f)
        renpy.quit(relaunch=False, status=0)

label main_menu:
    jump start

label start:
    python:
        import os, json
        folder = os.environ.get("RORUBIN_SESSION")
        moves = []
        if folder:
            with open(os.path.join(folder,"input.json")) as source:
                moves = json.load(source)
    $ move = choose_port("pier", {"board":"Board immediately","read":"Read the letter","walk":"Go home"})
    if move == "read":
        jump letter
    if move == "walk":
        $ choose_port("home", {}, "loss")
        return
    jump deck

label letter:
    $ move = choose_port("letter", {"post":"Post a reply","board":"Board immediately"})
    if move == "post":
        $ choose_port("postbox", {"board":"Board the ferry"})
    jump deck

label deck:
    $ choose_port("deck", {}, "win")
    return
