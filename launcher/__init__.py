"""F1 25 launcher tools. Independent from the CopilotoF1 telemetry/HUD."""
from launcher.navigator import (
    NavStep,
    NavigationConfig,
    NavigationResult,
    NavigationSequence,
    create_f125_time_trial_brazil_sequence,
    run_navigation_sequence,
    verify_udp_session,
)
from launcher.steam import (
    Installation,
    discover_installation,
    get_game_pids,
    is_game_running,
    launch_game,
    wait_for_game,
)

__version__ = "0.2.0"

__all__ = [
    "Installation",
    "NavStep",
    "NavigationConfig",
    "NavigationResult",
    "NavigationSequence",
    "create_f125_time_trial_brazil_sequence",
    "discover_installation",
    "get_game_pids",
    "is_game_running",
    "launch_game",
    "run_navigation_sequence",
    "verify_udp_session",
    "wait_for_game",
]
