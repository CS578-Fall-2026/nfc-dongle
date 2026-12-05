"""Load vehicle support when the first car command arrives."""

from protocol_const import INSTRUCTION_LOCK, INSTRUCTION_UNLOCK


_controller = None


def control_vehicle(instruction, config=None):
    global _controller

    try:
        import _bleio
    except ImportError:
        print("This firmware has no BLE module.")
        return

    if _bleio.adapter is None:
        print("This firmware has no BLE adapter configured.")
        return

    if instruction not in (INSTRUCTION_LOCK, INSTRUCTION_UNLOCK):
        raise ValueError("unsupported vehicle instruction")

    if config is None:
        import config as default_config

        config = default_config

    from manage_car import Controller

    try:
        if _controller is None or _controller.config is not config:
            if _controller is not None:
                _controller.close()
            _controller = Controller(config)

        if instruction == INSTRUCTION_UNLOCK:
            _controller.unlock()
            print("Vehicle command acknowledged: unlock vehicle")
        else:
            _controller.lock()
            print("Vehicle command acknowledged: lock vehicle")
    except _bleio.BluetoothError as error:
        raise OSError(str(error))
