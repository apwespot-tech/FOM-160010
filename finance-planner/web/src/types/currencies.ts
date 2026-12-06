export interface ExchangeRateBody {
    currency: string;
    date: string;
    nominal: number;
    value: string;
}

export interface ExchangeRateListBody {
    items: ExchangeRateBody[];
}

export interface ExchangeRate {
    currency: string;
    date: string;
    nominal: number;
    value: string;
}

export interface CurrencyOption {
    value: string;
    label: string;
    searchText: string;
}
