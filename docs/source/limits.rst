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

   kwargs[name]                # a key in a variable
   kwargs.items()              # all the keys at once
   options = kwargs            # read under another name
   def plot(**options): ...    # not called kwargs

Name them in ``extra_keys``.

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

``kwargs["color"] = "red"`` counts as reading ``color``, so a value that
the user gave and the function replaced is not reported.

Calls it does not follow
------------------------

A chain ends when its first function returns. ``async`` functions and
generators run after that, and threads run apart, so the tracked functions
they call start a chain of their own and report the keys of the others.

Functions without a source
--------------------------

Decorating a function raises ``OSError`` when Python cannot find its source:
one typed at the prompt of Python 3.11 or 3.12, or made with ``exec``.
