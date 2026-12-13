import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:web_to_app/main.dart';
import 'package:web_to_app/screens/home_screen.dart';
import 'package:web_to_app/screens/login_screen.dart';
import 'package:web_to_app/screens/register_screen.dart';
import 'package:web_to_app/services/auth_service.dart';

void main() {
  tearDown(() {
    AuthService.instance.logout();
  });

  group('LoginScreen UI & interactions', () {
    testWidgets('renders title, subtitle, and demo account card', (tester) async {
      await tester.pumpWidget(const MyApp());
      expect(find.text('Welcome Back'), findsOneWidget);
      expect(find.text('Sign in to continue to Web To App'), findsOneWidget);
      expect(find.text('Demo Account'), findsOneWidget);
      expect(find.text('Email: ${AuthService.demoEmail}'), findsOneWidget);
      expect(find.text('Password: ${AuthService.demoPassword}'), findsOneWidget);
    });

    testWidgets('password starts obscured and toggles visibility', (tester) async {
      await tester.pumpWidget(const MyApp());
      expect(find.byTooltip('Show password'), findsOneWidget);
      await tester.tap(find.byTooltip('Show password'));
      await tester.pump();
      expect(find.byTooltip('Hide password'), findsOneWidget);
      await tester.tap(find.byTooltip('Hide password'));
      await tester.pump();
      expect(find.byTooltip('Show password'), findsOneWidget);
    });

    testWidgets('Remember me checkbox defaults to checked and toggles', (tester) async {
      await tester.pumpWidget(const MyApp());
      Checkbox cb = tester.widget(find.byType(Checkbox));
      expect(cb.value, isTrue);
      await tester.tap(find.byType(Checkbox));
      await tester.pump();
      cb = tester.widget(find.byType(Checkbox));
      expect(cb.value, isFalse);
    });

    testWidgets('Use demo login populates email and password fields', (tester) async {
      await tester.pumpWidget(const MyApp());
      await tester.tap(find.text('Use demo login'));
      await tester.pump();
      expect(find.text(AuthService.demoEmail), findsOneWidget);
      expect(find.text(AuthService.demoPassword), findsOneWidget);
    });

    testWidgets('Remember me unchecked logs in with Session: Temporary', (tester) async {
      await tester.pumpWidget(const MyApp());
      await tester.tap(find.byType(Checkbox));
      await tester.pump();
      await tester.tap(find.text('Use demo login'));
      await tester.pump();
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pumpAndSettle();
      expect(find.text('Session: Temporary'), findsOneWidget);
    });

    testWidgets('Remember me checked logs in with Session: Remembered', (tester) async {
      await tester.pumpWidget(const MyApp());
      await tester.tap(find.text('Use demo login'));
      await tester.pump();
      await tester.tap(find.byKey(const Key('login_submit_button')));
      await tester.pumpAndSettle();
      expect(find.text('Session: Remembered'), findsOneWidget);
    });

    final invalidEmails = [
      'abc',
      'user@',
      '@domain.com',
      'user@domain',
      'user@domain.',
      'user name@domain.com',
      'a@b@c.com',
      'no-at.com',
      'bad@.com',
      'test@sub.',
      '12345',
      'foo@bar/baz',
      'dot@end.',
      'space @x.com',
      'x@y',
      'hello@world',
      '@@',
      'missing.tld@host',
      'inv@lid@mail.org',
      'plain_text',
    ];
    for (final email in invalidEmails) {
      testWidgets('LoginScreen validates invalid email "$email"', (tester) async {
        await tester.pumpWidget(const MyApp());
        await tester.enterText(find.byKey(const Key('login_email_field')), email);
        await tester.enterText(find.byKey(const Key('login_password_field')), 'password123');
        await tester.tap(find.byKey(const Key('login_submit_button')));
        await tester.pumpAndSettle();
        expect(find.text('Please enter a valid email address'), findsOneWidget);
      });
    }

    final shortPasswords = ['a', '12', 'abc', '1234', 'abcde', 'pw1', 'x', 'xy', 'xyz', '12345'];
    for (final pwd in shortPasswords) {
      testWidgets('LoginScreen rejects short password len=${pwd.length} ($pwd)', (tester) async {
        await tester.pumpWidget(const MyApp());
        await tester.enterText(find.byKey(const Key('login_email_field')), 'demo@example.com');
        await tester.enterText(find.byKey(const Key('login_password_field')), pwd);
        await tester.tap(find.byKey(const Key('login_submit_button')));
        await tester.pumpAndSettle();
        expect(find.text('Password must be at least 6 characters'), findsOneWidget);
      });
    }

    for (var i = 1; i <= 15; i++) {
      testWidgets('LoginScreen shows error for wrong credentials #$i', (tester) async {
        await tester.pumpWidget(const MyApp());
        await tester.enterText(find.byKey(const Key('login_email_field')), 'bad$i@example.com');
        await tester.enterText(find.byKey(const Key('login_password_field')), 'wrongpass$i');
        await tester.tap(find.byKey(const Key('login_submit_button')));
        await tester.pumpAndSettle();
        expect(find.text('Invalid email or password.'), findsOneWidget);
      });
    }
  });

  group('RegisterScreen validation & workflows', () {
    Future<void> openRegister(WidgetTester tester) async {
      await tester.pumpWidget(const MyApp());
      final btn = find.byKey(const Key('go_to_register_button'));
      await tester.ensureVisible(btn);
      await tester.tap(btn);
      await tester.pumpAndSettle();
    }

    testWidgets('navigates to RegisterScreen and back via AppBar back button', (tester) async {
      await openRegister(tester);
      expect(find.text('Register'), findsOneWidget);
      await tester.tap(find.byTooltip('Back'));
      await tester.pumpAndSettle();
      expect(find.text('Welcome Back'), findsOneWidget);
    });

    final invalidNames = ['', ' ', 'A', 'b', ' X ', '1', 'Z', 'm', '  q  ', 'k'];
    for (var i = 0; i < invalidNames.length; i++) {
      testWidgets('RegisterScreen rejects invalid name case #$i', (tester) async {
        await openRegister(tester);
        await tester.enterText(find.byKey(const Key('register_name_field')), invalidNames[i]);
        await tester.enterText(find.byKey(const Key('register_email_field')), 'valid$i@test.com');
        await tester.enterText(find.byKey(const Key('register_password_field')), 'secret123');
        await tester.enterText(find.byKey(const Key('register_confirm_password_field')), 'secret123');
        final submit = find.byKey(const Key('register_submit_button'));
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        final expectedMsg = invalidNames[i].trim().isEmpty
            ? 'Please enter your name'
            : 'Name must be at least 2 characters';
        expect(find.text(expectedMsg), findsOneWidget);
      });
    }

    final regInvalidEmails = [
      'nope',
      'user@',
      '@host.com',
      'a@b',
      'a@b.',
      'a@.com',
      'a b@c.com',
      'x@y@z.com',
      'test@domain',
      '123@',
      'bad_email',
      'user@do main.org',
      'user@domaincom',
      'no@tld',
      'a@b/c.com',
    ];
    for (final email in regInvalidEmails) {
      testWidgets('RegisterScreen rejects invalid email "$email"', (tester) async {
        await openRegister(tester);
        await tester.enterText(find.byKey(const Key('register_name_field')), 'Valid Name');
        await tester.enterText(find.byKey(const Key('register_email_field')), email);
        await tester.enterText(find.byKey(const Key('register_password_field')), 'secret123');
        await tester.enterText(find.byKey(const Key('register_confirm_password_field')), 'secret123');
        final submit = find.byKey(const Key('register_submit_button'));
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        expect(find.text('Please enter a valid email address'), findsOneWidget);
      });
    }

    final regShortPasswords = ['', 'a', 'ab', '123', 'abcd', '12345', 'pw', 'xy', 'z123', 'pass1'];
    for (var i = 0; i < regShortPasswords.length; i++) {
      testWidgets('RegisterScreen rejects short/empty password case #$i', (tester) async {
        await openRegister(tester);
        final pwd = regShortPasswords[i];
        await tester.enterText(find.byKey(const Key('register_name_field')), 'Valid Name');
        await tester.enterText(find.byKey(const Key('register_email_field')), 'pcheck$i@test.com');
        await tester.enterText(find.byKey(const Key('register_password_field')), pwd);
        await tester.enterText(find.byKey(const Key('register_confirm_password_field')), pwd);
        final submit = find.byKey(const Key('register_submit_button'));
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        final expectedMsg = pwd.isEmpty
            ? 'Please enter your password'
            : 'Password must be at least 6 characters';
        expect(find.text(expectedMsg), findsOneWidget);
      });
    }

    for (var i = 1; i <= 15; i++) {
      testWidgets('RegisterScreen catches mismatched confirm password #$i', (tester) async {
        await openRegister(tester);
        await tester.enterText(find.byKey(const Key('register_name_field')), 'Mismatch User');
        await tester.enterText(find.byKey(const Key('register_email_field')), 'mis$i@test.com');
        await tester.enterText(find.byKey(const Key('register_password_field')), 'secret123$i');
        await tester.enterText(find.byKey(const Key('register_confirm_password_field')), 'other999$i');
        final submit = find.byKey(const Key('register_submit_button'));
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        expect(find.text('Passwords do not match'), findsOneWidget);
      });
    }

    testWidgets('RegisterScreen password visibility toggle changes icon', (tester) async {
      await openRegister(tester);
      expect(find.byIcon(Icons.visibility_outlined), findsOneWidget);
      await tester.tap(find.byIcon(Icons.visibility_outlined));
      await tester.pump();
      expect(find.byIcon(Icons.visibility_off_outlined), findsOneWidget);
    });

    for (var i = 1; i <= 5; i++) {
      testWidgets('RegisterScreen rejects duplicate demo email #$i', (tester) async {
        await openRegister(tester);
        await tester.enterText(find.byKey(const Key('register_name_field')), 'Duplicate $i');
        await tester.enterText(find.byKey(const Key('register_email_field')), 'demo@example.com');
        await tester.enterText(find.byKey(const Key('register_password_field')), 'secret123');
        await tester.enterText(find.byKey(const Key('register_confirm_password_field')), 'secret123');
        final submit = find.byKey(const Key('register_submit_button'));
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        expect(find.text('An account with this email already exists.'), findsOneWidget);
      });
    }

    for (var i = 1; i <= 20; i++) {
      testWidgets('RegisterScreen registers unique user wtest_$i and navigates to HomeScreen', (tester) async {
        await openRegister(tester);
        final name = 'Student Test $i';
        final email = 'wtest_$i@college.edu';
        await tester.enterText(find.byKey(const Key('register_name_field')), name);
        await tester.enterText(find.byKey(const Key('register_email_field')), email);
        await tester.enterText(find.byKey(const Key('register_password_field')), 'pass1234');
        await tester.enterText(find.byKey(const Key('register_confirm_password_field')), 'pass1234');
        final submit = find.byKey(const Key('register_submit_button'));
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        expect(find.text('Signed in as $name'), findsOneWidget);
        expect(find.text(email), findsOneWidget);
      });
    }
  });

  group('HomeScreen & Responsive Screen Sizes', () {
    for (var i = 1; i <= 5; i++) {
      testWidgets('HomeScreen displays user #$i and signs out via body Sign Out button', (tester) async {
        final user = AuthUser(name: 'Home User $i', email: 'home$i@edu.org');
        await tester.pumpWidget(
          MaterialApp(home: HomeScreen(user: user, rememberMe: i.isEven)),
        );
        expect(find.text('Signed in as Home User $i'), findsOneWidget);
        expect(find.text('home$i@edu.org'), findsOneWidget);
        expect(
          find.text(i.isEven ? 'Session: Remembered' : 'Session: Temporary'),
          findsOneWidget,
        );
        await tester.tap(find.text('Sign Out'));
        await tester.pumpAndSettle();
        expect(find.text('Welcome Back'), findsOneWidget);
      });

      testWidgets('HomeScreen signs out via AppBar logout_button #$i', (tester) async {
        final user = AuthUser(name: 'Bar User $i', email: 'bar$i@edu.org');
        await tester.pumpWidget(
          MaterialApp(home: HomeScreen(user: user, rememberMe: true)),
        );
        await tester.tap(find.byKey(const Key('logout_button')));
        await tester.pumpAndSettle();
        expect(find.text('Welcome Back'), findsOneWidget);
      });
    }

    final screenSizes = <String, Size>{
      'small_phone_320x568': const Size(320, 568),
      'iphone_375x812': const Size(375, 812),
      'pixel_412x915': const Size(412, 915),
      'tablet_768x1024': const Size(768, 1024),
      'landscape_1024x768': const Size(1024, 768),
      'desktop_1440x900': const Size(1440, 900),
    };

    for (final entry in screenSizes.entries) {
      testWidgets('LoginScreen renders without overflow on ${entry.key}', (tester) async {
        tester.view.physicalSize = entry.value;
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });
        await tester.pumpWidget(const MaterialApp(home: LoginScreen()));
        await tester.pumpAndSettle();
        expect(find.text('Welcome Back'), findsOneWidget);
        expect(tester.takeException(), isNull);
      });

      testWidgets('RegisterScreen renders without overflow on ${entry.key}', (tester) async {
        tester.view.physicalSize = entry.value;
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });
        await tester.pumpWidget(const MaterialApp(home: RegisterScreen()));
        await tester.pumpAndSettle();
        expect(find.text('Create Account'), findsWidgets);
        expect(tester.takeException(), isNull);
      });

      testWidgets('HomeScreen renders without overflow on ${entry.key}', (tester) async {
        tester.view.physicalSize = entry.value;
        tester.view.devicePixelRatio = 1.0;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });
        await tester.pumpWidget(
          const MaterialApp(
            home: HomeScreen(
              user: AuthUser(name: 'Responsive User', email: 'resp@edu.org'),
              rememberMe: true,
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Signed in as Responsive User'), findsOneWidget);
        expect(tester.takeException(), isNull);
      });
    }
  });
}
