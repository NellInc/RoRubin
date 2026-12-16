extends SceneTree

func _initialize():
    var path = OS.get_environment("RORUBIN_SESSION")
    var moves = JSON.parse_string(FileAccess.get_file_as_string(path + "/input.json"))
    var at = "platform"
    for move in moves:
        if at == "platform" and move == "lift":
            at = "library"
        elif at == "platform" and move == "stairs":
            at = "landing"
        elif at == "landing" and move == "enter":
            at = "library"
        elif at == "landing" and move == "back":
            at = "platform"
        else:
            quit(2)
            return
    var options = {"platform":{"stairs":"Climb the stairs","lift":"Take the lift"},
        "landing":{"enter":"Browse first editions","back":"Go back"},"library":{}}
    var f = FileAccess.open(path + "/state.json",FileAccess.WRITE)
    f.store_string(JSON.stringify({"state":at,"actions":options[at],"end":"win" if at=="library" else null}))
    f.close()
    quit()
