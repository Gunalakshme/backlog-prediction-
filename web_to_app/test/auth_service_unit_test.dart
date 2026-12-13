import 'package:flutter_test/flutter_test.dart';
import 'package:web_to_app/services/auth_service.dart';

void main() {
  tearDown(() {
    AuthService.instance.logout();
  });

  group('AuthUser & AuthException models', () {
    for (var i = 1; i <= 5; i++) {
      test('AuthUser stores name and email #$i', () {
        final user = AuthUser(name: 'Student $i', email: 's$i@college.edu');
        expect(user.name, 'Student $i');
        expect(user.email, 's$i@college.edu');
      });

      test('AuthException toString returns message #$i', () {
        final ex = AuthException('Auth error code $i');
        expect(ex.message, 'Auth error code $i');
        expect(ex.toString(), 'Auth error code $i');
      });
    }
  });

  group('AuthService.validateName', () {
    final emptyNames = [null, '', ' ', '   ', '\t', '\n', '  \t '];
    for (var i = 0; i < emptyNames.length; i++) {
      test('rejects blank name case #$i', () {
        expect(AuthService.validateName(emptyNames[i]), 'Please enter your name');
      });
    }

    final tooShortNames = ['A', 'b', ' X ', '1', '!', ' Z  ', 'm', 'q'];
    for (final name in tooShortNames) {
      test('rejects single-character trimmed name "$name"', () {
        expect(
          AuthService.validateName(name),
          'Name must be at least 2 characters',
        );
      });
    }

    final validNames = [
      'Al',
      'Bo',
      'Alice Smith',
      'Bob Johnson',
      'Charlie Brown',
      'David Miller',
      'Gunalakshme P',
      'Dr. Sarah Jenkins',
      'Prof. Alan Turing',
      'Dr. Nikola Tesla',
      '  Jane Doe  ',
      'Jean-Luc Picard',
      "O'Connor",
      'A. K. Sharma',
      'Priya R',
      'Kiran Kumar',
      'Ananya S',
      'Vikram Raj',
      'Meera Devi',
      'Arjun Nair',
    ];
    for (final name in validNames) {
      test('accepts valid name "$name"', () {
        expect(AuthService.validateName(name), isNull);
      });
    }
  });

  group('AuthService.validateEmail', () {
    final emptyEmails = [null, '', ' ', '   ', '\t'];
    for (var i = 0; i < emptyEmails.length; i++) {
      test('rejects blank email case #$i', () {
        expect(
          AuthService.validateEmail(emptyEmails[i]),
          'Please enter your email',
        );
      });
    }

    final invalidEmails = [
      'plainaddress',
      'missingat.com',
      '@missinglocal.com',
      'user@',
      'user@domain',
      'user@domain.',
      'user@.com',
      'user name@domain.com',
      'user@do main.com',
      'user@@domain.com',
      'a@b@c.com',
      'user@localhost',
      'test@sub.',
      'test@.sub.com',
      'hello world',
      '12345',
      'foo@bar/baz.com',
      'foo\t@bar.com',
      'foo@bar\n.com',
      'no_tld@server',
      'missing_dot@domaincom',
      '@',
      '@.',
      '.@.',
      'user@domain..',
    ];
    for (final email in invalidEmails) {
      test('rejects invalid email "$email"', () {
        expect(
          AuthService.validateEmail(email),
          'Please enter a valid email address',
        );
      });
    }

    final validEmails = [
      'demo@example.com',
      'alice@college.edu',
      'bob.johnson@univ.ac.in',
      'sarah_cse@dept.org',
      'alan+test@research.io',
      'nikola123@mech.net',
      '  trimmed@example.com  ',
      'USER@DOMAIN.COM',
      'a@b.co',
      'first.last@sub.domain.com',
      'student01@cse.edu',
      'student02@ece.edu',
      'student03@me.edu',
      'student04@it.edu',
      'student05@eee.edu',
      'student06@civil.edu',
      'faculty_head@campus.edu',
      'admin.portal@school.org',
      'x-y_z@test-domain.dev',
      'guna.p@student.edu',
    ];
    for (final email in validEmails) {
      test('accepts valid email "$email"', () {
        expect(AuthService.validateEmail(email), isNull);
      });
    }
  });

  group('AuthService.validatePassword', () {
    final emptyPasswords = [null, ''];
    for (var i = 0; i < emptyPasswords.length; i++) {
      test('rejects empty password case #$i', () {
        expect(
          AuthService.validatePassword(emptyPasswords[i]),
          'Please enter your password',
        );
      });
    }

    final shortPasswords = [
      ' ',
      'a',
      '1',
      'ab',
      '12',
      'abc',
      '123',
      'abcd',
      '1234',
      'abcde',
      '12345',
      '     ',
      '!@#\$%',
      'pass1',
      'pw123',
      '00000',
      'zzzzz',
      'xy123',
    ];
    for (final pwd in shortPasswords) {
      test('rejects short password "${pwd.replaceAll(' ', '_')}" (len=${pwd.length})', () {
        expect(
          AuthService.validatePassword(pwd),
          'Password must be at least 6 characters',
        );
      });
    }

    final validPasswords = [
      '123456',
      'abcdef',
      'password123',
      'guna@2323',
      'Secr3t!',
      '      ',
      'long_secure_password_2026',
      'AbCdEf',
      'P@ssw0rd',
      'myPass99',
      'flutter3',
      'arrear!1',
      'exam2026',
      'test_pw1',
      'validPwd',
    ];
    for (final pwd in validPasswords) {
      test('accepts valid password len=${pwd.length}', () {
        expect(AuthService.validatePassword(pwd), isNull);
      });
    }
  });

  group('AuthService login, register, logout flows', () {
    test('demo login succeeds and sets currentUser', () async {
      final user = await AuthService.instance.login(
        email: AuthService.demoEmail,
        password: AuthService.demoPassword,
      );
      expect(user.name, AuthService.demoName);
      expect(user.email, AuthService.demoEmail);
      expect(AuthService.instance.currentUser?.email, AuthService.demoEmail);
    });

    test('login normalizes whitespace and uppercase email', () async {
      final user = await AuthService.instance.login(
        email: '  DEMO@EXAMPLE.COM  ',
        password: AuthService.demoPassword,
      );
      expect(user.email, AuthService.demoEmail);
    });

    test('logout clears currentUser', () async {
      await AuthService.instance.login(
        email: AuthService.demoEmail,
        password: AuthService.demoPassword,
      );
      AuthService.instance.logout();
      expect(AuthService.instance.currentUser, isNull);
    });

    for (var i = 1; i <= 5; i++) {
      test('wrong password attempt #$i throws AuthException', () async {
        await expectLater(
          AuthService.instance.login(
            email: AuthService.demoEmail,
            password: 'wrong_password_$i',
          ),
          throwsA(isA<AuthException>()),
        );
      });

      test('unknown email login #$i throws AuthException', () async {
        await expectLater(
          AuthService.instance.login(
            email: 'unknown_$i@example.com',
            password: 'password123',
          ),
          throwsA(isA<AuthException>()),
        );
      });
    }

    for (var i = 1; i <= 6; i++) {
      test('register creates account unit_user_$i and allows subsequent login', () async {
        final email = 'unit_user_$i@campus.edu';
        final registered = await AuthService.instance.register(
          name: 'Unit User $i',
          email: '  UNIT_USER_$i@CAMPUS.EDU ',
          password: 'pass123$i',
        );
        expect(registered.name, 'Unit User $i');
        expect(registered.email, email);
        AuthService.instance.logout();

        final loggedIn = await AuthService.instance.login(
          email: email,
          password: 'pass123$i',
        );
        expect(loggedIn.name, 'Unit User $i');
      });
    }

    test('duplicate registration with demoEmail throws AuthException', () async {
      await expectLater(
        AuthService.instance.register(
          name: 'Dup Demo',
          email: 'DEMO@example.com',
          password: 'password123',
        ),
        throwsA(isA<AuthException>()),
      );
    });

    for (var len = 1; len <= 15; len++) {
      test('password boundary length=$len validation matches >=6 rule', () {
        final pwd = 'x' * len;
        final result = AuthService.validatePassword(pwd);
        if (len < 6) {
          expect(result, 'Password must be at least 6 characters');
        } else {
          expect(result, isNull);
        }
      });
    }

    for (var len = 1; len <= 10; len++) {
      test('name boundary length=$len validation matches >=2 rule', () {
        final name = 'N' * len;
        final result = AuthService.validateName(name);
        if (len < 2) {
          expect(result, 'Name must be at least 2 characters');
        } else {
          expect(result, isNull);
        }
      });
    }
  });
}
