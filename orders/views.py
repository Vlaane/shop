import json
import uuid
from http import HTTPStatus

from django.conf import settings
from django.http import HttpResponse, HttpResponseRedirect
from django.urls import reverse, reverse_lazy
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView, TemplateView
from django.views.generic.edit import CreateView
from yookassa import Configuration, Payment
from yookassa.domain.notification import WebhookNotification

from common.views import TitleMixin
from orders.forms import OrderForm
from orders.models import Order
from products.models import Basket
from store.settings import ACCOUNT_ID_YOOKASSA, SECRET_KEY_YOOKASSA


class SuccessTemplateView(TemplateView):
    template_name = 'orders/success.html'
    title = 'Store - Спасибо за заказ!'


class CanceledTemplateView(TemplateView):
    template_name = 'orders/cancled.html'


class OrderListView(TitleMixin, ListView):
    template_name = 'orders/orders.html'
    title = 'Store - Заказы'
    queryset = Order.objects.all()

    def get_queryset(self):
        queryset = super(OrderListView, self).get_queryset()
        return queryset.filter(initiator=self.request.user)


class OrderDetailView(DetailView):
    template_name = 'orders/order.html'
    model = Order

    def get_context_data(self, **kwargs):
        context = super(OrderDetailView, self).get_context_data(**kwargs)
        context['title'] = f'Store - Заказ №{self.object.id}'
        return context


class OrderCreateView(TitleMixin, CreateView):
    template_name = 'orders/order-create.html'
    form_class = OrderForm
    success_url = reverse_lazy('orders:order_create')
    title = 'Store - Оформление заказа'

    Configuration.account_id = ACCOUNT_ID_YOOKASSA
    Configuration.secret_key = SECRET_KEY_YOOKASSA

    def post(self, request, *args, **kwargs):
        super(OrderCreateView, self).post(request, *args, **kwargs)

        payment = Payment.create({
            "amount": {
                "value": f"{Basket.objects.filter(user=request.user).total_sum()}",
                "currency": "RUB"
            },
            "confirmation": {
                "type": "redirect",
                "return_url": '{}{}'.format(settings.DOMAIN_NAME, reverse('orders:order_success')),
            },
            'metadata': {
                'order_id': self.object.id
            },
            "capture": True,
            "description": f"Заказ №{self.object.id}"
        }, uuid.uuid4())
        return HttpResponseRedirect(payment.confirmation.confirmation_url, status=HTTPStatus.SEE_OTHER)

    def form_valid(self, form):
        form.instance.initiator = self.request.user
        return super(OrderCreateView, self).form_valid(form)


@csrf_exempt
@require_POST
def yookassa_webhook_view(request):
    payload = request.body.decode('utf-8')

    if not payload:
        return HttpResponse(status=400)  # Nothing arrived

    try:
        payload_dict = json.loads(payload)
        notification_object = WebhookNotification(payload_dict)
    except json.JSONDecodeError as e:
        print(f'DecodeError JSON: {e}')
        return HttpResponse(status=400)

    if notification_object.event == 'payment.succeeded':
        order_id = int(notification_object.object.metadata['order_id'])
        order = Order.objects.get(id=order_id)
        order.update_after_successful_payment()

    return HttpResponse(status=200)
