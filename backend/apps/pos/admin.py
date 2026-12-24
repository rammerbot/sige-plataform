from django.contrib import admin
from .models import POSTerminal, POSSession, POSTicket, POSTicketLine

admin.site.register(POSTerminal)
admin.site.register(POSSession)
admin.site.register(POSTicket)
admin.site.register(POSTicketLine)
