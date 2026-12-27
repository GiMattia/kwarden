.. Print the warnings, so that pytest compares them

   >>> getfixture("print_warnings")

Guide
=====

Track a chain of calls
----------------------

Decorate each function that reads keys from ``**kwargs``:

>>> from kwarden import track_kwargs
>>> @track_kwargs
... def draw(**kwargs):
...     return kwargs.get("width", 1)
>>> @track_kwargs
... def plot(**kwargs):
...     return kwargs.get("color", "black"), draw(**kwargs)
>>> plot(color="red", width=2, colour="blue")
UnusedKwargWarning: Unused kwargs: {'colour'} in function plot of __main__
('red', 2)

``width`` is read by ``draw``, so only ``colour`` is reported.

What counts as read
-------------------

The names of its parameters, and a key whose name is written in the function
in one of these ways. ``**kwargs`` can have any other name:

.. code-block:: python

   kwargs["color"]
   kwargs.get("color")
   kwargs.pop("color")
   kwargs.setdefault("color", "black")
   "color" in kwargs
   "color" not in kwargs

When the function may read any key, all of them count:

.. code-block:: python

   kwargs[name]              # also with get, pop, setdefault and in
   kwargs.items()            # also with keys and values
   for key in kwargs: ...

Keys the function does not name
-------------------------------

Give them in ``extra_keys``, for example when they go to another library:

>>> @track_kwargs(extra_keys={"color", "alpha"})
... def line(**kwargs):
...     return dict(**kwargs)
>>> line(color="red", alpha=0.5)
{'color': 'red', 'alpha': 0.5}

Only the keys you give and those written in the function count then, so a
typo is reported even with ``kwargs[name]``:

>>> @track_kwargs(extra_keys={"color"})
... def pick(name, **kwargs):
...     return kwargs[name]
>>> pick("color", color="red", colour="blue")
UnusedKwargWarning: Unused kwargs: {'colour'} in function pick of __main__
'red'

See the keys of a function
--------------------------

>>> from kwarden import tracked_keys
>>> tracked_keys(pick)
ReadKeys(names=frozenset({'color'}), every=False)

With ``every=True`` the function may read any key, so no typo is reported:
give its keys in ``extra_keys``.

Keys that depend on another one
-------------------------------

Here ``size`` means something only when a legend is asked for:

>>> def legend(size=1):
...     return size
>>> @track_kwargs(switch_keys={"legpos": legend})
... def show(**kwargs):
...     return kwargs.get("legpos", "no legend")
>>> show(legpos="top", size=2)
'top'
>>> show(size=2)
UnusedKwargWarning: Unused kwargs: {'size'} in function show of __main__
'no legend'

Your own warning
----------------

Set the options once, and use the result on all your functions:

>>> from kwarden import UnusedKwargWarning
>>> class MylibWarning(UnusedKwargWarning):
...     pass
>>> track = track_kwargs(category=MylibWarning, package="mylib")
>>> @track
... def scatter(**kwargs):
...     return kwargs.get("marker", "o")
>>> scatter(maker="x")
MylibWarning: Unused kwargs: {'maker'} in function scatter of __main__
'o'

With ``category``, your users can filter your warnings alone. With
``package``, the name of your library, the warning points at your user's
line, and never at one of yours.

In your tests
-------------

Turn the warnings into errors, and a wrong keyword inside your library
fails its test:

.. code-block:: toml

   [tool.pytest.ini_options]
   filterwarnings = ["error::kwarden.UnusedKwargWarning"]
