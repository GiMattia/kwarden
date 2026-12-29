.. Print the warnings, so that pytest compares them

   >>> getfixture("print_warnings")

Known limits
============

kwarden is still in alpha and under development, therefore some of these
limits will go away in the next versions.

kwarden reads the source of a function and never runs it. A key used in a
way it does not see is reported, although nothing is wrong.

Keys it does not see
--------------------

.. code-block:: python

   options = kwargs            # read under another name
   def draw(ax, options): ...  # a dictionary not called kwargs
   kwargs[name] += 1           # changed through a variable

Name them in ``extra_keys``.

A function inside another, with its own ``**``, needs the decorator too:

.. code-block:: python

   @track_kwargs
   def plot(**options):
       @track_kwargs
       def inner(**option): ...
       inner(**options)

A keyword of ``switch_keys`` counts only when it is given by name:

>>> from kwarden import track_kwargs
>>> def legend(size=1):
...     return size
>>> @track_kwargs(switch_keys={"legpos": legend})
... def plot(legpos=None, **kwargs):
...     return legpos
>>> plot(legpos="top", size=2)
'top'
>>> plot("top", size=2)
UnusedKwargWarning: Unused kwargs: {'size'} in function plot of __main__
'top'

Keys it sees too easily
-----------------------

A function that may read any key hides a typo, also from the functions that
call it:

>>> @track_kwargs
... def pick(name, **kwargs):
...     return kwargs[name]
>>> @track_kwargs
... def draw(**kwargs):
...     return pick("color", **kwargs)
>>> draw(color="red", colour="blue")
'red'

Name the keys of ``pick`` in its ``extra_keys``, and ``colour`` is reported.

``kwargs["color"] = "red"`` counts as reading ``color``, so a value that
the user gave and the function replaced is not reported. With
``del kwargs["color"]`` alone, it is.

Calls it does not follow
------------------------

A chain ends when its first function returns. ``async`` functions and
generators run after that, and threads run apart, so the tracked functions
they call start a chain of their own and report the keys of the others.

Functions without a source
--------------------------

Python cannot give the source of every function: one typed at the prompt of
Python 3.11 or 3.12, made with ``exec`` or written in C, a
``functools.partial``, or some lambdas, as one beside another. They count as
reading every key, so a typo is not reported.

Decorators in the wrong place
-----------------------------

Above a class, ``@staticmethod`` or ``@classmethod``, ``@track_kwargs`` does
nothing. It goes on ``__init__``, or below:

.. code-block:: python

   @staticmethod
   @track_kwargs
   def draw(**kwargs): ...
