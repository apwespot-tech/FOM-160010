import { describe, expect, it } from 'vitest'

import { ApiError } from '@/api/client'

describe('ApiError', () => {
  it('extracts odometer warnings from confirmation errors', () => {
    const error = new ApiError(409, 'odometer_confirmation_required', 'Подтвердите значение', {
      warnings: [
        { code: 'large_jump', message: 'Пробег вырос на 7 500 км' },
        { code: 'high_daily_rate', message: 'Слишком высокий темп' },
      ],
    })
    expect(error.warnings).toHaveLength(2)
    expect(error.warnings[0]?.code).toBe('large_jump')
    expect(new ApiError(400, 'other', 'x').warnings).toEqual([])
  })

  it('maps validation details to field errors with Russian messages', () => {
    const error = new ApiError(422, 'validation_error', 'Проверьте поля', [
      { field: 'email', message: 'Input should be a valid email address' },
      { field: 'password', message: 'String should have at least 8 characters' },
      { field: 'email', message: 'duplicate message is ignored' },
    ])
    expect(error.fieldErrors).toEqual({
      email: 'Укажите корректный email',
      password: 'String should have at least 8 characters',
    })
  })
})
