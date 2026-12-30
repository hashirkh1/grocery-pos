"""
Importing this package registers every route the browser can call.

Each module here answers the requests of one section of the software.
"""
from . import login         # noqa: F401
from . import dashboard     # noqa: F401
from . import pos           # noqa: F401
from . import returns       # noqa: F401
from . import stock         # noqa: F401
from . import purchase      # noqa: F401
from . import widows        # noqa: F401
from . import reports       # noqa: F401
from . import users         # noqa: F401
from . import settings      # noqa: F401
