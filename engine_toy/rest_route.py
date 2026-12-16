"""The compiled Nodus table class for a REST chip's loopback route."""


class RestRoute:
    def __init__(self, game_ip: int, game_port: int, local_port: int, action_count: int) -> None:
        self.game_ip = game_ip
        self.game_port = game_port
        self.local_port = local_port
        self.action_count = action_count

    def resolve(self, game_ip: int, game_port: int) -> int:
        """Return the configured loopback port, or zero for an unknown address."""
        if game_ip == self.game_ip:
            if game_port == self.game_port:
                return self.local_port
        return 0

    def offered_actions(self, game_ip: int, game_port: int) -> int:
        """Return the number of REST-chip declarations visible at this address."""
        if game_ip == self.game_ip:
            if game_port == self.game_port:
                return self.action_count
        return 0
