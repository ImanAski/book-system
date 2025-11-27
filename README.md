# Library Management

## What is this?
This is a Book management system implemented using a 3-layer arcthitecture for
educational purpose.

## How To Run

first decide between `web` or `gui`, for `web` interface uncomment
```python
web_app.run(debug=True)
```

and for `gui` interface uncomment
```python
root = tk.Tk()
app = LibraryApp(root)
root.mainloop()
```

Run
```bash
uv run library_system.py
```

## Why two separate repo?
این قسمت رو فارسی مینویسم تا متوجه بشی.
در وب و به خصوص فاسک هر ریکوئست در یک thread جدا پردازش می‌شود. وبرای حل این مشکل ما در 
ابتدای هر ریکوئست یک کانکشن جدا برای دیتابیس درست می‌کنیم.

## شمشم چگونه این کد را ارائه دهد
برای ارائه کد می‌تونی جداگانه هر کدوم از اینترفیس‌های رو ارائه بدی. همه بخشهای کد رو بخون
و اگه سوالی هست بپرس. پروژه از سیستم `uv` استفاده می‌کند
