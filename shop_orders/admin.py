from decimal import Decimal

from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ('book', 'quantity', 'unit_price')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('book')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'created_at',
        'status',
        'total_amount',
    )
    list_display_links = ('id',)
    list_editable = ('status',)
    list_filter = ('status', 'created_at')
    search_fields = ('=id', 'user__username', 'user__email')
    date_hierarchy = 'created_at'
    ordering = ('-created_at', '-pk')
    readonly_fields = ('user', 'created_at', 'total_amount')
    fields = ('user', 'created_at', 'status', 'total_amount')
    inlines = (OrderItemInline,)
    list_select_related = ('user',)

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related('user')
            .prefetch_related('items')
        )

    @admin.display(description='Сумма заказа')
    def total_amount(self, obj):
        return sum(
            (
                item.unit_price * item.quantity
                for item in obj.items.all()
            ),
            Decimal('0.00'),
        )
