.. Print the warnings, so that pytest compares them

   >>> getfixture("print_warnings")

kwarden
=======

.. toctree::
   :hidden:

   guide
   api
   limits
   changelog

kwarden warns about the ``**kwargs`` that no function in a call chain
reads, such as a typo:

>>> from kwarden import track_kwargs
>>> @track_kwargs
... def plot(**kwargs):
...     return kwargs.get("color", "black")
>>> plot(colour="red")
UnusedKwargWarning: Unused kwargs: {'colour'} in function plot of __main__
'black'

The warning also names the file and the line of the call. Without
``@track_kwargs``, the result is the same and nothing says why.

Installation
------------

.. code-block:: console

   $ python -m pip install kwarden

kwarden needs Python 3.11 or newer, and has no dependencies.
