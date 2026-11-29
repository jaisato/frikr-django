# -*- coding: utf-8 -*-
from django import forms

class LoginForm(forms.Form):

	usr = forms.CharField(label="Nombre de usuario")
	# strip=False, as in Django's own AuthenticationForm: a password is exactly
	# what was typed. CharField strips by default, so "  secret  " reached
	# authenticate() as "secret" and a password with leading or trailing
	# spaces - which createsuperuser, changepassword and the admin keep - could
	# never log in here.
	pwd = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput())
