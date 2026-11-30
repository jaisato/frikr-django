# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from django.shortcuts import render, redirect
from django.contrib.auth import logout as dj_logout, authenticate, login as dj_login
from users.forms import LoginForm
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import View


class LoginView(View):
	def get(self, request):
		form = LoginForm()
		error_msg = []

		context = {
			'errors'    : error_msg,
			'login_form': form
		}

		return render(request, 'users/login.html', context)

	def post(self, request):
		error_msg = []
		form = LoginForm(request.POST)

		if form.is_valid():
			username = form.cleaned_data.get('usr')
			password = form.cleaned_data.get('pwd')
			user = authenticate(username=username, password=password)

			if user is None and password != password.strip():
				# Accounts created through the API while it trimmed passwords have
				# the trimmed one stored, and this form trimmed what was typed too:
				# typed with its spaces, that password has always logged in here.
				user = authenticate(username=username, password=password.strip())

			if user is None:
				error_msg.append('Invalid username or password')
			else:
				if user.is_active:
					dj_login(request, user)

					return redirect(self.get_redirect_url(request))
				else:
					error_msg.append('User is not active')

		context = {
			'errors'    : error_msg,
			'login_form': form
		}

		return render(request, 'users/login.html', context)

	@staticmethod
	def get_redirect_url(request):
		"""
		Where to send the user once they are logged in.

		`?next=` was passed straight to redirect(), so anyone could hand out
		https://this-site/login/?next=https://evil.example/, and a victim who
		logged in - seeing a genuine login page on the real domain, which is
		the whole point of the trick - landed on the attacker's page already
		trusting it. The usual follow-up is a lookalike asking them to sign in
		"again".

		url_has_allowed_host_and_scheme() is what Django's own LoginView uses
		for this (it was called is_safe_url() until Django 3.0; the old name was
		removed in 4.0): it rejects absolute URLs pointing anywhere but this host,
		and require_https stops an https session being bounced down to http.

		Falls back to the 'photos_home' view name, which is what redirect()
		received before whenever `next` was absent.
		"""
		next_url = request.GET.get('next')

		if next_url and url_has_allowed_host_and_scheme(
			url=next_url,
			allowed_hosts={request.get_host()},
			require_https=request.is_secure(),
		):
			return next_url

		return 'photos_home'


class LogoutView(View):
	"""
	POST only. A GET logout can be triggered cross-site by any <img src> or
	link, so a third-party page could sign users out at will (logout CSRF).
	Django's own LogoutView dropped GET in 5.0 for the same reason; a POST
	goes through CsrfViewMiddleware.
	"""

	def post(self, request):

		if request.user.is_authenticated:
			dj_logout(request)

		return redirect('photos_home')
