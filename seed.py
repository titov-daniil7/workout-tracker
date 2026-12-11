"""Добавляет демонстрационные записи; повторный запуск добавит их снова."""
from app import app, db

with app.app_context():
    c = db()
    squat = c.execute('INSERT INTO exercises(name,muscle,description) VALUES(?,?,?)', ('Приседания', 'Ноги', 'Пример упражнения')).lastrowid
    press = c.execute('INSERT INTO exercises(name,muscle,description) VALUES(?,?,?)', ('Жим лёжа', 'Грудь', 'Пример упражнения')).lastrowid
    for day, weight in [('2026-11-01', 40), ('2026-11-08', 45), ('2026-11-15', 50)]:
        workout = c.execute('INSERT INTO workouts(day,name,note) VALUES(?,?,?)', (day, 'Демонстрационная тренировка', 'Учебные данные')).lastrowid
        c.execute('INSERT INTO sets(workout_id,exercise_id,reps,weight) VALUES(?,?,?,?)', (workout, squat, 8, weight))
        c.execute('INSERT INTO sets(workout_id,exercise_id,reps,weight) VALUES(?,?,?,?)', (workout, press, 10, 30))
    c.commit()
    print('Демонстрационные данные добавлены.')
