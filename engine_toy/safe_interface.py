"""The Safe's object menu. Only actions published by a fitted board can be selected."""
from collections import OrderedDict

import house_stock


class SafeInterface:
    def __init__(self, bank):
        self.bank = bank
        self.paths = OrderedDict()
        self.commands = {}

        def leaf(key, label, command):
            self.commands[key] = command
            return dict(label=label, action=key)

        def branch(key, label, children):
            return dict(id=key, label=label, children=children)

        choices = [leaf("balance", "Balance", "balance")]
        if "interest" in bank.cards.enabled:
            choices.append(branch("accounts", "Accounts", [
                leaf("terms", "Rates and terms", "accounts"),
                *[leaf("choose."+p, "Choose "+p, "choose "+p) for p in bank.settings["accounts"]]]))
        if "stock" in bank.cards.enabled:
            choices.append(branch("stock", "Mill stock", [
                leaf("catalogue", "Catalogue", "stock"),
                *[leaf("quote."+k, k, "quote 1 "+k) for k in house_stock.FORMS]]))
        if "market" in bank.cards.enabled:
            choices.append(branch("markets", "Markets", [
                leaf("inventory", "Inventory", "market holdings"),
                branch("btc", "Virtual BTC", [
                    leaf("book", "Order book", "btc book"), leaf("depth", "Waterfall", "btc waterfall"),
                    leaf("trade", "Request a quote", "btc help")]),
                leaf("coin", "Meowdoku coin", "market coin")]))
        self.tree = branch("safe", "Safe", choices)

    def serve(self, command, *, player, session, path, turn, authorize):
        key = player, session
        text = " ".join(command.lower().split())
        trail = self.paths.get(key, ())
        def node():
            branch = self.tree
            for index in trail:
                branch = branch["children"][index]
            return branch

        def render():
            self.paths[key] = trail
            self.paths.move_to_end(key)
            if len(self.paths) > 4096:
                self.paths.popitem(last=False)
            selected = node()
            return "\n".join([selected["label"], *[f"{i}. {v['label']}" for i,v in
                    enumerate(selected["children"], 1)], "Choose a number or label. Back or exit."]), True

        if text in ("safe", "menu safe"):
            trail = ()
            return render()
        if text == "back":
            trail = trail[:-1]
            return render()
        if key in self.paths:
            fragment = text.removeprefix("choose ")
            numeric = fragment.isascii() and all(v.isdecimal() for v in fragment.split("."))
            selected = node()["children"]
            if numeric or any(c["label"].lower() == text for c in selected):
                parts = fragment.split(".") if numeric else [text]
                for i, part in enumerate(parts):
                    options = node()["children"]
                    index = int(part)-1 if numeric else next(j for j,c in enumerate(options) if c["label"].lower() == part)
                    if not 0 <= index < len(options):
                        raise ValueError("No such menu entry")
                    child = options[index]
                    if "action" in child:
                        if i+1 != len(parts):
                            raise ValueError("This entry has no submenu")
                        text = self.commands[child["action"]]
                    else:
                        trail += (index,)
                if "children" in child:
                    return render()
        self.paths.pop(key, None)
        args = dict(path=path, player=player, turn=turn)
        text = text.removeprefix("safe ")
        if text.split()[:1] in (["market"], ["btc"]):
            if "market" not in self.bank.cards.enabled:
                raise ValueError("Market card offline")
            from safe_market import command as market
            return market(self.bank, text, authorize=lambda: authorize(player, session), **args), False
        return self.bank.command(text, **args), False
