"""n.proxy — общая HTTP(S)-proxy подсистема n.suite."""
__version__ = "1.0"
__build__ = 10
__label__ = f"{__version__} (Build {__build__})"

from .proxy import ProxyConfig, ProxyError, build_opener, load_config, save_config, test_proxy

__all__ = ["ProxyConfig", "ProxyError", "build_opener", "load_config", "save_config", "test_proxy"]
