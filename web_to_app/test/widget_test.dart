import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:web_to_app/main.dart';
import 'package:web_to_app/services/auth_service.dart';

void main() {
  testWidgets('Shows validation errors on empty login submit', (tester) async {
    await tester.pumpWidget(const MyApp());

    await tester.tap(find.byKey(const Key('login_submit_button')));
    await tester.pumpAndSettle();

    expect(find.text('Please enter your email'), findsOneWidget);
    expect(find.text('Please enter your password'), findsOneWidget);
  });

  testWidgets('Shows error message for invalid credentials', (tester) async {
    await tester.pumpWidget(const MyApp());

    await tester.enterText(
      find.byKey(const Key('login_email_field')),
      'wrong@example.com',
    );
    await tester.enterText(
      find.byKey(const Key('login_password_field')),
      'wrongpass',
    );
    await tester.tap(find.byKey(const Key('login_submit_button')));
    await tester.pumpAndSettle();

    expect(find.text('Invalid email or password.'), findsOneWidget);
  });

  testWidgets('Demo login succeeds and logout returns to login screen', (
    tester,
  ) async {
    await tester.pumpWidget(const MyApp());

    await tester.tap(find.text('Use demo login'));
    await tester.pump();

    await tester.tap(find.byKey(const Key('login_submit_button')));
    await tester.pumpAndSettle();

    expect(find.text('Signed in as ${AuthService.demoName}'), findsOneWidget);
    expect(find.text(AuthService.demoEmail), findsOneWidget);

    await tester.tap(find.byKey(const Key('logout_button')));
    await tester.pumpAndSettle();

    expect(find.text('Welcome Back'), findsOneWidget);
  });

  testWidgets('Can register a new account and sign in', (tester) async {
    await tester.pumpWidget(const MyApp());

    final goToRegister = find.byKey(const Key('go_to_register_button'));
    await tester.ensureVisible(goToRegister);
    await tester.tap(goToRegister);
    await tester.pumpAndSettle();

    await tester.enterText(
      find.byKey(const Key('register_name_field')),
      'Alice',
    );
    await tester.enterText(
      find.byKey(const Key('register_email_field')),
      'alice@example.com',
    );
    await tester.enterText(
      find.byKey(const Key('register_password_field')),
      'secret123',
    );
    await tester.enterText(
      find.byKey(const Key('register_confirm_password_field')),
      'secret123',
    );

    final submitRegister = find.byKey(const Key('register_submit_button'));
    await tester.ensureVisible(submitRegister);
    await tester.tap(submitRegister);
    await tester.pumpAndSettle();

    expect(find.text('Signed in as Alice'), findsOneWidget);
    expect(find.text('alice@example.com'), findsOneWidget);
  });
}
