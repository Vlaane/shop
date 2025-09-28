from datetime import timedelta
from http import HTTPStatus

from django.test import TestCase
from django.urls import reverse
from django.utils.timezone import now

from users.models import EmailVerification, User


class UserRegistrationViewTestCase(TestCase):
    fixtures = ['socialapp.json']

    def setUp(self):
        self.data = {
            'first_name': 'Vlas', 'last_name': 'Nedelko',
            'username': 'vln', 'email': 'jkjk@gmail.com',
            'password1': '12344321vc', 'password2': '12344321vc',
        }
        self.path = reverse('users:registration')

    def test_user_registration_get(self):
        response = self.client.get(self.path)

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.context_data['title'], 'Store - Регистрация')
        self.assertTemplateUsed(response, 'users/registration.html')

    def test_user_registration_post_success(self):
        username = self.data['username']
        self.assertFalse(User.objects.filter(username=username).exists())
        response = self.client.post(self.path, self.data)

        # check creating of user
        self.assertRedirects(response, reverse('users:login'))
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertTrue(User.objects.filter(username=username).exists())

        # check creating of email verification
        email_verification = EmailVerification.objects.filter(user__username=username)
        self.assertTrue(email_verification.exists())
        self.assertEqual(
            email_verification.first().expiration.date(),
            (now() + timedelta(hours=48)).date()
        )

    def test_user_registration_post_error(self):
        User.objects.create_user(username=self.data['username'])
        response = self.client.post(self.path, self.data)

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response, 'Пользователь с таким именем уже существует.', html=True)


class UserLoginViewTestCase(TestCase):
    fixtures = ['socialapp.json']

    def setUp(self):
        self.data = {
            'username': 'vlasn',
            'password': '12345',
        }
        User.objects.create_user(username=self.data['username'], password=self.data['password'])
        self.path = reverse('users:login')

    def test_user_login_get(self):
        response = self.client.get(self.path)

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, 'users/login.html')
        self.assertEqual(response.context_data['title'], 'Store - Авторизация')

    def test_user_login_post_success(self):
        username = self.data['username']
        response = self.client.post(self.path, self.data)

        self.assertTrue(User.objects.filter(username=username).exists())
        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.assertRedirects(response, reverse('index'))

    def test_user_login_post_error(self):
        self.UserNotExists = {
            'username': 'vlasnn',
            'password': '12345n',
        }
        response = self.client.post(self.path, self.UserNotExists)

        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertContains(response,
                            'Пожалуйста, введите правильные имя пользователя и пароль.'
                            ' Оба поля могут быть чувствительны к регистру.')
