import base64
from abc import abstractmethod
from collections.abc import Callable, Iterable, Mapping

import dill

from seahorse.utils.custom_exceptions import MethodNotImplementedError


class Serializable:
    """
    Abstract base class for objects that can be serialized to and from JSON.

    This class defines the interface for objects
    that need to be converted to JSON format and reconstructed from JSON data.
    Subclasses must implement the serialization and deserialization methods.

    Example:
        Concrete implementation of a serializable class

        ``` py
        class MyGameObject(Serializable):

            ...

            def to_json(self) -> dict:
                return {"id": self.id, "name": self.name}

            @classmethod
            def from_json(cls, data, **kwargs):
                return cls(id=data["id"], name=data["name"])
        ```
    """

    @staticmethod
    def encode_type(type_: type) -> str:
        """Encodes a class for use in a JSON-compatible payload.

        Args:
            type_ (type): Class to encode.

        Returns:
            str: Base64-encoded ``dill`` representation of the class.

        Note:
            This format supports dynamically defined game classes. A
            restricted type registry can replace it when remote sessions
            are introduced.
        """
        return base64.b64encode(dill.dumps(type_)).decode("ascii")

    @staticmethod
    def decode_type(value: str | bytes) -> type:
        """Decodes a class encoded by ``encode_type()``.

        Args:
            value (str | bytes): Base64 string produced by
                ``encode_type()``, or legacy raw ``dill`` bytes.

        Returns:
            type: Decoded class.

        !!! warning "Trusted payloads only"
            Decoding uses ``dill.loads`` and may execute arbitrary code.
            Only decode class payloads received from trusted clients.
        """
        if isinstance(value, str):
            value = base64.b64decode(value.encode("ascii"))
        return dill.loads(value)

    @abstractmethod
    def to_json(self) -> dict:
        """
        Converts the object to a JSON-serializable dictionary.

        Returns:
            dict:
                A dictionary representation of the object
                that can be serialized to JSON.

        Raises:
            MethodNotImplementedError:
                If the subclass does not implement this method.
        """
        raise MethodNotImplementedError()

    @classmethod
    @abstractmethod
    def from_json(cls, data: dict | str, **kwargs) -> "Serializable":
        """
        Creates an instance of the class from JSON data.

        Args:
            data (dict | str):
                Dictionary or stringified dictionary
                containing the serialized object data.
            **kwargs (dict[str, _]):
                Additional keyword arguments
                that may be needed for reconstruction.

        Returns:
            Serializable:
                An instance of the class reconstructed from the data.

        Raises:
            MethodNotImplementedError:
                If the subclass does not implement this method.
        """
        raise MethodNotImplementedError()

    @classmethod
    def sub_serialize(cls) -> Callable:
        """
        Returns a function that recursively serializes objects to JSON format.

        The returned function handles nested serialization of objects:

        - Serializable objects ([to_json][..to_json] method)
        - Mappings ([dict][])
        - Strings and bytes ([str][], [bytes][], [bytearray][])
        - Iterables ([list][], [tuple][], etc.)
        - Other objects (`__dict__` attribute)

        Returns:
            Callable:
                A function that takes an object and returns a JSON-serializable
                representation of it and its nested structures.
        """
        def method(x):
            if isinstance(x, Serializable):
                return method(x.to_json())
            if isinstance(x, Mapping):
                return {str(k): method(v) for k, v in x.items()}
            if isinstance(x, (str, bytes, bytearray)):
                return x
            if isinstance(x, Iterable):
                return [method(v) for v in x]
            if hasattr(x, "__dict__"):
                return {k: method(v) for k, v in x.__dict__.items()}
            return x
        return method
