import importlib
import inspect
import pkgutil
import logging
from typing import Dict, Type, Optional
from app.plugins.base import BasePlugin

logger = logging.getLogger(__name__)

class PluginRegistry:
    def __init__(self):
        self._plugins: Dict[str, BasePlugin] = {}

    def register(self, plugin_instance: BasePlugin):
        plugin_id = plugin_instance.metadata.id
        if plugin_id in self._plugins:
            logger.warning(f"El plugin '{plugin_id}' ya está registrado. Sobrescribiendo...")
        self._plugins[plugin_id] = plugin_instance
        logger.info(f"Plugin registrado con éxito: {plugin_id} ({plugin_instance.metadata.name})")

    def get(self, plugin_id: str) -> Optional[BasePlugin]:
        return self._plugins.get(plugin_id)

    def list_plugins(self) -> Dict[str, BasePlugin]:
        return self._plugins

    def discover_plugins(self, package_path="app.plugins"):
        """
        Escanea automáticamente todos los subpaquetes en app.plugins y registra
        las clases que hereden de BasePlugin.
        """
        try:
            package = importlib.import_module(package_path)
        except ImportError as e:
            logger.error(f"No se pudo importar el paquete de plugins {package_path}: {e}")
            return

        for _, module_name, is_pkg in pkgutil.iter_modules(package.__path__):
            if is_pkg:
                full_module_name = f"{package_path}.{module_name}.plugin"
                try:
                    module = importlib.import_module(full_module_name)
                    for _, obj in inspect.getmembers(module):
                        if (
                            inspect.isclass(obj)
                            and issubclass(obj, BasePlugin)
                            and obj is not BasePlugin
                        ):
                            instance = obj()
                            self.register(instance)
                except ImportError as e:
                    logger.debug(f"Módulo {full_module_name} no encontrado o sin plugin.py: {e}")
                except Exception as e:
                    logger.error(f"Error cargando plugin de {full_module_name}: {e}", exc_info=True)

registry = PluginRegistry()
